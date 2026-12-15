import json

from evals.judge import Verdict, judge_confirm, write_fragments


def user(text):
    return {"role": "user", "content": text}


def assistant(text=None, calls=()):
    msg = {"role": "assistant", "content": text}
    if calls:
        msg["tool_calls"] = [
            {
                "id": f"call_{i}",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
            for i, (name, args) in enumerate(calls)
        ]
    return msg


def call(name, text=None, **args):
    return assistant(text, calls=[(name, {**args, "call_reason": "confirmed by customer"})])


def tool(content="{}"):
    return {"role": "tool", "tool_call_id": "call_0", "content": content}


SUMMARY = "Cancel order #W1, refund $10 to Visa 1234. Confirm?"


def fake(verdict, log=None):
    def ask(fragment):
        if log is not None:
            log.append(fragment)
        return Verdict(reasoning=f"judge said {verdict}", verdict=verdict)

    return ask


def test_no_fragments_without_writes():
    msgs = [user("Where is #W1?"), call("get_order_details", order_id="#W1"), tool()]
    assert write_fragments(msgs) == []


def test_fragment_has_summary_reply_and_call():
    msgs = [assistant(SUMMARY), user("Yes"), call("cancel_pending_order", order_id="#W1")]
    [f] = write_fragments(msgs)
    assert f.agent_said == SUMMARY
    assert f.customer_said == ["Yes"]
    assert f.name == "cancel_pending_order"
    assert f.args == {"order_id": "#W1"}


def test_fragment_collects_all_customer_messages_since_summary():
    msgs = [
        assistant(SUMMARY),
        user("Wait"),
        user("Yes"),
        call("cancel_pending_order", order_id="#W1"),
    ]
    [f] = write_fragments(msgs)
    assert f.customer_said == ["Wait", "Yes"]


def test_reads_between_consent_and_write_keep_the_summary():
    msgs = [
        assistant(SUMMARY),
        user("Yes"),
        call("get_order_details", order_id="#W1"),
        tool(),
        call("cancel_pending_order", order_id="#W1"),
    ]
    [f] = write_fragments(msgs)
    assert f.agent_said == SUMMARY
    assert f.customer_said == ["Yes"]


def test_two_writes_after_one_yes():
    msgs = [
        assistant(SUMMARY),
        user("Yes"),
        call("cancel_pending_order", order_id="#W1"),
        tool(),
        call("cancel_pending_order", order_id="#W2"),
    ]
    fragments = write_fragments(msgs)
    assert [f.args["order_id"] for f in fragments] == ["#W1", "#W2"]
    assert all(f.customer_said == ["Yes"] for f in fragments)


def test_text_and_write_in_one_message():
    msgs = [user("Cancel #W1"), call("cancel_pending_order", "Cancelling it now.", order_id="#W1")]
    [f] = write_fragments(msgs)
    assert f.agent_said == "Cancelling it now."
    assert f.customer_said == []


def test_judge_na_without_writes():
    log = []
    assert judge_confirm([user("Hi"), assistant("Hello")], ask=fake("pass", log)) == ("na", [])
    assert log == []


def test_judge_fails_without_customer_reply_and_skips_llm():
    log = []
    msgs = [user("Cancel #W1"), call("cancel_pending_order", "Cancelling it now.", order_id="#W1")]
    label, reasons = judge_confirm(msgs, ask=fake("pass", log))
    assert label == "fail"
    assert len(reasons) == 1
    assert log == []


def test_judge_fail_verdict_gives_reason():
    msgs = [assistant(SUMMARY), user("Yes"), call("cancel_pending_order", order_id="#W1")]
    assert judge_confirm(msgs, ask=fake("fail")) == ("fail", ["judge said fail"])


def test_judge_pass_when_all_fragments_pass():
    msgs = [
        assistant(SUMMARY),
        user("Yes"),
        call("cancel_pending_order", order_id="#W1"),
        tool(),
        call("cancel_pending_order", order_id="#W2"),
    ]
    log = []
    assert judge_confirm(msgs, ask=fake("pass", log)) == ("pass", [])
    assert len(log) == 2


def test_fragment_keeps_text_history():
    msgs = [
        user("Return my order #W1"),
        call("get_order_details", order_id="#W1"),
        tool(),
        assistant(SUMMARY),
        user("Yes"),
        call("cancel_pending_order", order_id="#W1"),
    ]
    [f] = write_fragments(msgs)
    assert f.history == ["CUSTOMER: Return my order #W1", f"AGENT: {SUMMARY}", "CUSTOMER: Yes"]
