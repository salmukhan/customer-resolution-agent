from types import SimpleNamespace

from agent.loop import reject_batched_writes


def call(call_id, name):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments="{}"))


def test_single_read_is_allowed():
    assert reject_batched_writes([call("a", "get_order_details")]) == {}


def test_single_write_is_allowed():
    assert reject_batched_writes([call("a", "cancel_pending_order")]) == {}


def test_parallel_reads_are_allowed():
    calls = [
        call("a", "get_order_details"),
        call("b", "get_order_details"),
        call("c", "get_user_details"),
    ]
    assert reject_batched_writes(calls) == {}


def test_write_next_to_read_is_rejected():
    calls = [call("a", "get_order_details"), call("b", "cancel_pending_order")]
    assert set(reject_batched_writes(calls)) == {"b"}


def test_two_writes_are_both_rejected():
    calls = [call("a", "cancel_pending_order"), call("b", "cancel_pending_order")]
    assert set(reject_batched_writes(calls)) == {"a", "b"}


def test_transfer_must_be_alone():
    calls = [call("a", "get_order_details"), call("b", "transfer_to_human_agents")]
    assert set(reject_batched_writes(calls)) == {"b"}


def test_error_names_the_tool():
    calls = [call("a", "get_order_details"), call("b", "cancel_pending_order")]
    assert "cancel_pending_order" in reject_batched_writes(calls)["b"]
