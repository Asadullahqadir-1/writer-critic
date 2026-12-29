import pytest
from pydantic import ValidationError

import agents
from agents import Marks, write


def marks(a, b, c, *fixes):
    return Marks(answers_the_brief=a, clear=b, specific=c, fixes=list(fixes))


def play(monkeypatch, drafts, scores):
    prompts, drafts, scores = [], iter(drafts), iter(scores)
    monkeypatch.setattr(agents, "ask", lambda system, user: prompts.append(user) or next(drafts))
    monkeypatch.setattr(agents, "ask_json", lambda *a: next(scores))
    return prompts


def test_stops_when_good_enough_and_passes_on_the_fixes(monkeypatch):
    prompts = play(monkeypatch, ["one", "two"], [marks(3, 4, 4, "Add an example"), marks(4, 5, 4)])
    text, history = write("brief", 10, 5)
    assert text == "two" and len(history) == 2 and "Add an example" in prompts[1]


def test_keeps_the_best_draft_when_a_rewrite_is_worse(monkeypatch):
    play(monkeypatch, ["good", "worse"], [marks(4, 4, 3), marks(2, 2, 2)])
    assert write("brief", 10, 2)[0] == "good"


def test_length_is_counted_in_code(monkeypatch):
    prompts = play(monkeypatch, ["a b c d e", "a b"], [marks(5, 5, 5), marks(4, 4, 4)])
    assert write("brief", 3, 3)[0] == "a b"
    assert "from 5 to under 3 words" in prompts[1]


def test_marks_must_be_in_range():
    with pytest.raises(ValidationError):
        marks(9, 1, 1)


def test_low_marks_without_reasons_still_give_the_writer_something_to_do(monkeypatch):
    prompts = play(monkeypatch, ["one", "two"], [marks(4, 2, 4, " "), marks(4, 4, 4)])
    assert write("brief", 10, 2)[0] == "two"
    assert "low marks for: clear." in prompts[1]


def test_the_best_draft_is_saved_but_never_replaces_a_file(tmp_path, monkeypatch):
    output = tmp_path / "text.md"
    play(monkeypatch, ["good", "worse"], [marks(4, 4, 3), marks(2, 2, 2)])
    monkeypatch.setattr("sys.argv", ["agents.py", "brief", "--rounds", "2", "--save", str(output)])
    agents.main()
    assert output.read_text(encoding="utf-8") == "good\n"
    with pytest.raises(ValueError, match="already exists"):
        agents.main()


def test_the_brief_can_come_from_a_file(tmp_path, monkeypatch):
    (tmp_path / "brief.txt").write_text("Explain rain.\nFor children.", encoding="utf-8")
    prompts = play(monkeypatch, ["draft"], [marks(5, 5, 5)])
    monkeypatch.setattr("sys.argv", ["agents.py", f"@{tmp_path / 'brief.txt'}"])
    agents.main()
    assert prompts == ["Explain rain.\nFor children."]
    monkeypatch.setattr("sys.argv", ["agents.py", "  "])
    with pytest.raises(ValueError, match="empty"):
        agents.main()


def test_both_the_writer_and_the_editor_know_the_tone(monkeypatch):
    seen = []
    monkeypatch.setattr(agents, "ask", lambda system, user: seen.append(system) or "text")
    monkeypatch.setattr(agents, "ask_json", lambda system, user, shape: seen.append(user) or marks(5, 5, 5))
    write("brief", 10, 1, tone="formal")
    assert all("Tone: formal" in text for text in seen) and len(seen) == 2


def test_every_draft_can_be_shown(monkeypatch, capsys):
    play(monkeypatch, ["first try", "second try"], [marks(3, 3, 3, "More"), marks(5, 5, 5)])
    monkeypatch.setattr("sys.argv", ["agents.py", "brief", "--show"])
    agents.main()
    out = capsys.readouterr().out
    assert "first try" in out and out.count("second try") == 2


def test_your_own_text_is_the_first_draft(tmp_path, monkeypatch, capsys):
    (tmp_path / "mine.txt").write_text("my own words\n", encoding="utf-8")
    prompts = play(monkeypatch, ["better words"], [marks(3, 3, 3, "Be warmer"), marks(5, 5, 5)])
    monkeypatch.setattr("sys.argv", ["agents.py", "brief", "--draft", str(tmp_path / "mine.txt")])
    agents.main()
    assert len(prompts) == 1 and "my own words" in prompts[0] and "better words" in capsys.readouterr().out
    (tmp_path / "mine.txt").write_text(" ", encoding="utf-8")
    with pytest.raises(ValueError, match="is empty"):
        agents.main()


def test_the_best_round_matches_the_draft_that_was_kept(monkeypatch):
    play(monkeypatch, ["far too long for this", "short one", "short two"], [marks(5, 5, 5), marks(3, 3, 3), marks(3, 3, 3)])
    lengths = []
    text, history = write("brief", 3, 3, lambda number, m, length, draft: lengths.append((length, 0)))
    assert (text, agents.best_round(history, lengths, 3)) == ("short one", 2)


def test_required_words_are_checked_in_code(monkeypatch):
    prompts = play(monkeypatch, ["Come along", "Come on Monday, free  entry"], [marks(5, 5, 5), marks(4, 4, 4)])
    text, history = write("brief", 10, 3, must=["monday", "Free entry"])
    assert text.startswith("Come on Monday") and len(history) == 2 and "Use the words: monday, Free entry." in prompts[1]
    assert agents.missing("The mondays", ["Monday"]) == ["Monday"]


def test_unwanted_words_are_removed(monkeypatch):
    prompts = play(monkeypatch, ["A very good day", "A good day"], [marks(5, 5, 5), marks(4, 4, 4)])
    text, history = write("brief", 10, 3, avoid=["very", "nice"])
    assert text == "A good day" and "Remove the words: very." in prompts[1] and "nice" not in prompts[1]


def test_every_round_is_kept_in_the_log(monkeypatch, tmp_path):
    import json
    play(monkeypatch, ["one", "two"], [marks(2, 4, 4, "More detail"), marks(4, 4, 4)])
    monkeypatch.setattr("sys.argv", ["agents.py", "brief", "--log", str(tmp_path / "log.json")])
    agents.main()
    log = json.loads((tmp_path / "log.json").read_text(encoding="utf-8"))
    assert [(r["round"], r["draft"], r["clear"]) for r in log] == [(1, "one", 4), (2, "two", 4)] and log[0]["fixes"] == ["More detail"]
    with pytest.raises(ValueError, match="already exists"):
        agents.main()


def test_a_stricter_pass_mark_takes_more_rounds(monkeypatch):
    for enough, rounds in ((4, 1), (5, 2)):
        play(monkeypatch, ["one", "two"], [marks(4, 4, 4), marks(5, 5, 5)])
        assert len(write("brief", 10, 3, enough=enough)[1]) == rounds


def test_a_text_that_is_too_short_is_extended(monkeypatch):
    prompts = play(monkeypatch, ["one two", "one two three four"], [marks(5, 5, 5), marks(4, 4, 4)])
    text, _ = write("brief", 10, 3, at_least=4)
    assert text == "one two three four" and "It has 2 words and needs at least 4." in prompts[1]


def test_curly_apostrophes_are_the_same_as_straight_ones():
    assert agents.missing("We don\u2019t stop", ["don't"]) == []
    assert agents.missing("We don't stop", ["don\u2019t", "never"]) == ["never"]


def test_long_sentences_are_sent_back(monkeypatch):
    prompts = play(monkeypatch, ["one two three four. five", "one two. three four"], [marks(5, 5, 5), marks(4, 4, 4)])
    text, history = write("brief", 10, 3, sentence=3)
    assert text == "one two. three four" and len(history) == 2 and "one two three four." in prompts[1]
