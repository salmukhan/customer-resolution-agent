import json

from evals.checks import hit_step_limit, missing_info, ungrounded_auth_calls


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


def call(name, **args):
    return assistant(calls=[(name, {**args, "call_reason": "test"})])


def tool(content="{}"):
    return {"role": "tool", "tool_call_id": "call_0", "content": content}


def steps(n):
    out = []
    for _ in range(n):
        out += [call("get_order_details", order_id="#W1"), tool()]
    return out


def test_missing_info_found_after_normalizing():
    msgs = [user("refund?"), assistant("Your refund is $1,093.34.")]
    assert missing_info(msgs, ["1093.34"]) == []


def test_missing_info_case_insensitive():
    msgs = [assistant("The order is Pending.")]
    assert missing_info(msgs, ["pending"]) == []


def test_missing_info_reports_missing():
    msgs = [assistant("Done.")]
    assert missing_info(msgs, ["1093.34", "delivered"]) == ["1093.34", "delivered"]


def test_missing_info_ignores_customer_text():
    msgs = [user("Is it 1093.34?"), assistant("Let me check.")]
    assert missing_info(msgs, ["1093.34"]) == ["1093.34"]


def test_missing_info_handles_tool_call_messages_without_text():
    msgs = [call("get_order_details", order_id="#W1"), tool(), assistant("Total: 42.10")]
    assert missing_info(msgs, ["42.10"]) == []


def test_auth_grounded_email():
    msgs = [
        user("My email is a.b@example.com"),
        call("find_user_id_by_email", email="a.b@example.com"),
    ]
    assert ungrounded_auth_calls(msgs) == []


def test_auth_empty_email_is_ungrounded():
    msgs = [user("Hi"), call("find_user_id_by_email", email="")]
    result = ungrounded_auth_calls(msgs)
    assert len(result) == 1
    assert result[0][0] == "find_user_id_by_email"


def test_auth_value_said_only_after_the_call():
    msgs = [
        user("Hi"),
        call("find_user_id_by_email", email="x@example.com"),
        tool("Error: User not found"),
        user("x@example.com"),
    ]
    assert len(ungrounded_auth_calls(msgs)) == 1


def test_auth_name_zip_grounded_case_insensitive():
    msgs = [
        user("I'm yusuf rossi, zip 19122"),
        call("find_user_id_by_name_zip", first_name="Yusuf", last_name="Rossi", zip="19122"),
    ]
    assert ungrounded_auth_calls(msgs) == []


def test_auth_invented_zip_is_ungrounded():
    msgs = [
        user("I'm Yusuf Rossi"),
        call("find_user_id_by_name_zip", first_name="Yusuf", last_name="Rossi", zip="19122"),
    ]
    assert len(ungrounded_auth_calls(msgs)) == 1


def test_auth_ignores_other_tools():
    msgs = [user("Hi"), call("get_order_details", order_id="#W999")]
    assert ungrounded_auth_calls(msgs) == []


def test_step_limit_not_reached():
    msgs = [user("Hi"), *steps(2), assistant("Done.")]
    assert hit_step_limit(msgs, max_steps=3) is False


def test_step_limit_reached_in_one_turn():
    msgs = [user("Hi"), *steps(3)]
    assert hit_step_limit(msgs, max_steps=3) is True


def test_step_limit_resets_on_customer_message():
    msgs = [user("Hi"), *steps(2), assistant("Anything else?"), user("Yes"), *steps(2)]
    assert hit_step_limit(msgs, max_steps=3) is False
