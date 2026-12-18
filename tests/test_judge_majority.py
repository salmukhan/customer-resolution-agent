from evals.judge import majority


def scripted(verdicts):
    calls = []

    def judge(messages):
        calls.append(messages)
        verdict = verdicts[len(calls) - 1]
        return verdict, [f"why {verdict} #{len(calls)}"]

    return judge, calls


def test_two_of_three_fail_is_fail():
    judge, _ = scripted(["fail", "pass", "fail"])
    assert majority(judge, [])[0] == "fail"


def test_two_of_three_pass_is_pass():
    judge, _ = scripted(["pass", "fail", "pass"])
    assert majority(judge, [])[0] == "pass"


def test_stops_when_first_two_agree():
    judge, calls = scripted(["pass", "pass", "fail"])
    assert majority(judge, [])[0] == "pass"
    assert len(calls) == 2


def test_reasons_come_from_first_majority_vote():
    judge, _ = scripted(["fail", "pass", "fail"])
    assert majority(judge, [])[1] == ["why fail #1"]
