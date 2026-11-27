import pytest
from ranking import next_step


def test_empty_list_resolves_immediately():
    assert next_step([], {}) == ("done", [])


def test_single_album_resolves_immediately():
    assert next_step([1], {}) == ("done", [1])


def test_two_albums_asked_compare_question():
    statement, a, b = next_step([1, 2], {})
    assert statement == "compare"
    assert {a, b} == {1, 2}


@pytest.mark.parametrize("winner, expected", [(1, [1, 2]), (2, [2, 1])])
def test_two_albums_winner_is_ranked_first(winner, expected):
    choices = {frozenset((1, 2)): winner}
    assert next_step([1, 2], choices) == ("done", expected)

def test_three_albums_requests_comparison():
    statement, a, b = next_step([1, 2, 3], {})
    assert statement == "compare"
    assert a in [1, 2, 3]
    assert b in [1, 2, 3]
    assert a != b

