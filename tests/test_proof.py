"""The rule itself, on histories in memory."""
import re

from helpers import DAY, commit, issue

from not_before.picture import page, svg
from not_before.proof import prove
from not_before.report import data, span, text


def false(commits, papers):
    return [c.id for c in prove(commits, papers).false]


def test_a_commit_cannot_be_older_than_a_file_that_it_holds():
    assert false([commit("a", 10)], {"a": issue(20)}) == ["a"]
    assert false([commit("a", 20)], {"a": issue(10)}) == []


def test_children_cannot_be_older_than_the_files_of_their_ancestors():
    history = [commit("a", 20), commit("b", 5, "a"), commit("c", 6, "b"), commit("d", 30, "c")]
    assert false(history, {"a": issue(18)}) == ["b", "c"]


def test_a_side_branch_does_not_accuse_its_siblings():
    history = [commit("a", 1), commit("old", 5, "a"), commit("new", 30, "a"), commit("merge", 31, "old", "new")]
    assert false(history, {"new": issue(29)}) == []


def test_a_merge_is_younger_than_both_sides():
    history = [commit("a", 1), commit("old", 5, "a"), commit("new", 30, "a"), commit("merge", 6, "old", "new")]
    assert false(history, {"new": issue(29)}) == ["merge"]


def test_one_day_of_clock_error_is_forgiven_but_not_two():
    assert false([commit("a", 19.1)], {"a": issue(20)}) == []
    r = prove([commit("a", 19.1)], {"a": issue(20)})
    assert r.earliest(r.commits[0]) == r.commits[0].commit_time             # the picture does not move it either
    assert false([commit("a", 18.0)], {"a": issue(20)}) == ["a"]


def test_an_old_author_date_alone_is_no_lie():
    """A rebase keeps the author date and brings in newer files. Honest projects do this every day."""
    r = prove([commit("a", 25, author=3)], {"a": issue(20)})
    assert r.false == [] and [c.id for c in r.old_author] == ["a"]
    assert prove([commit("a", 25, author=19.1)], {"a": issue(20)}).old_author == []           # a day of clock error is forgiven here too
    assert "by up to 17 days" in text(r) and "do not count on these dates" in text(r)
    assert data(r)["only_author_date_impossible"] == 1


def test_nothing_is_said_about_commits_without_evidence():
    r = prove([commit("a", 1), commit("b", 3, "a"), commit("c", 9, "b"), commit("d", 10, "c")], {"c": issue(8)})
    assert [c.id for c in r.unknown] == ["a", "b"]
    assert "Nothing is known about 2 commits (they say 2023-11-15 to 2023-11-17): no known file in them or before them." in text(r)


def test_the_whole_text_and_the_whole_answer_for_programs():
    a, b, c, d, e = (x * 40 for x in "abcde")
    history = [commit(a, 1), commit(b, 30, a), commit(c, 8, b), commit(d, 28, c), commit(e, 41, d)]
    r = prove(history, {b: issue(25), d: issue(40)})           # c is wrong because of b, d because of its own file
    assert text(r) == """FALSE DATES: 2 of 5 commits carry a date that is impossible.
Commit cccccccccc says 2023-11-22. It was made after commit bbbbbbbbbb, which holds the hash of
npm daily 1.0.25, a file that did not exist before 2023-12-09.
This date is too early by at least 17 days.
4 of the 5 commits were made after 2023-12-09, whatever they say.
Do not use the dates of this history to judge its age or its care.
The dates of 2 other commits are possible, which does not prove that they are true.
Nothing is known about 1 commit (it says 2023-11-15): no known file in it or before it."""
    assert data(r) == {"verdict": "false", "commits": 5, "impossible": 2, "possible": 2, "unknown": 1, "only_author_date_impossible": 0, "shallow_clone": False, "worst": {
        "commit": c, "says": "2023-11-22", "not_before": "2023-12-09", "because_of": "npm daily 1.0.25", "found_in": b}}
    assert "Commit dddddddddd says 2023-12-12. It holds the hash of" in text(prove(history[3:], {d: issue(40)}))
    honest, empty = prove(history[:2], {b: issue(25)}), prove(history, {})
    assert (data(honest)["verdict"], data(empty)["verdict"]) == ("none found", "cannot check")
    assert "CANNOT CHECK" in text(empty) and "rest on the word of its author alone" in text(empty)


def test_a_long_history_does_not_make_a_huge_picture():
    many = [commit(str(k), k / 100) for k in range(5000)]
    picture = svg(prove(many, {"0": issue(1)}))
    assert 600 < picture.count("<rect") < 1500 and "One square is 8 commits" in picture


def test_the_picture_and_the_table_show_the_same_as_the_text():
    r = prove([commit("a", 1), commit("b", 3, "a"), commit("c", 5, "b"), commit("d", 41, "c")], {"b": issue(20), "c": issue(40)})
    squares = [(kind, float(x)) for kind, x in re.findall(r'<rect class="(ghost|bad|ok|no)" x="([0-9.]+)"', svg(r))]
    assert sorted(kind for kind, _ in squares) == ["bad", "bad", "ghost", "ghost", "no", "ok"]
    assert min(x for kind, x in squares if kind == "bad") > max(x for kind, x in squares if kind == "ghost")     # they fly to the right
    assert "Impossible: it holds files that did not exist before 2023-12-04" not in svg(r)      # nothing is known about its start
    assert "2 of its 4 commits have a date that is impossible" in svg(r) and "Grey: nothing is known" in svg(r)
    assert "Impossible: it holds files that did not exist before 2023-12-04" in svg(prove([commit("b", 3)], {"b": issue(20)}))
    assert "No commit holds a known file" in svg(prove([commit("a", 1)], {})) and "Grey" not in svg(prove([commit("a", 1)], {}))
    strongest = page(r).split("<tr>")[2]
    assert "npm daily 1.0.40" in strongest and "35 days" in strongest


def test_without_a_false_date_the_text_promises_nothing():
    """An old lockfile fits to any younger date, so nobody can say how far the dates may have been moved already."""
    t = text(prove([commit("a", 55)], {"a": issue(2)}))
    assert "does not prove that the dates are true" in t and "--before" in t and "--exclude-newer" in t and "would have seen" not in t


def test_a_first_day_is_named_only_when_it_says_more_than_the_dates():
    """A model once read "made after 2025-09" as the first month of a project that was younger than that."""
    assert "2 of the 2 commits were made after 2023-12-04" in text(prove([commit("a", 5), commit("b", 10, "a")], {"a": issue(20)}))
    useless = text(prove([commit("a", 12), commit("b", 15, "a")], {"a": issue(9), "b": issue(30)}))
    assert "FALSE DATES: 1 of 2" in useless and "were made after" not in useless


def test_lengths_are_rounded_to_the_careful_side():
    assert "at least 1 day." in text(prove([commit("a", 18.4)], {"a": issue(20)}))                                    # 1.6 days
    assert "by up to 2 days" in text(prove([commit("a", 25, author=18.6)], {"a": issue(20)}))                         # 1.4 days
    assert (span(1820 * DAY), span(1820 * DAY, up=True)) == ("4.9 years", "5.0 years")                                # 4.98 years


def test_an_old_list_of_files_says_so():
    fresh, old = (text(prove([commit("a", 100)], {"a": issue(20)}, known_until=issue(d).time)) for d in (99, 60))
    assert "ends on" not in fresh and "ends on" in old
