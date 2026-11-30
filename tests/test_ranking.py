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


def test_three_albums_completes_ranking_after_first_comparison():
    choices = {frozenset((1, 2)): 1}
    result = next_step([1, 2, 3], choices)
    print("Actual result: ", result)
    assert result[0] == "compare"
    _, a, b = result
    assert 3 in {a, b}
    assert {a, b}.issubset({1, 2, 3})
    assert a != b


def test_previously_asked_question_is_recognised():
    choices, album_ids = {frozenset((1, 2)): 1, frozenset((1, 3)): 3}, [1, 2, 3]
    result = next_step([1, 2, 3], choices)
    print(result)
    statement, a, b = result
    assert statement == "compare"
    assert {a, b} == {2, 3}


def test_three_albums_requests_second_comparison_when_third_loses():
    choices, album_ids = {frozenset((1, 2)): 1, frozenset((1, 3)): 1}, [1, 2, 3]
    result = next_step(album_ids, choices)
    assert result[0] == "compare"
    _, a, b = result
    assert {a, b} == {2, 3}


def test_third_album_is_inserted_in_middle():
    choices = {frozenset((1, 2)): 1, frozenset((1, 3)): 1, frozenset((2, 3)): 3}
    assert next_step([1, 2, 3], choices) == ("done", [1, 3, 2])


def test_third_album_is_inserted_last():
    choices = {frozenset((1, 2)): 1, frozenset((1, 3)): 1, frozenset((2, 3)): 2}
    assert next_step([1, 2, 3], choices) == ("done", [1, 2, 3])


def test_four_album_initally_requires_comparison():
    result = next_step([1, 2, 3, 4], {})
    assert result[0] == "compare"
    _, a, b = result
    assert {a, b} == {1, 2}


def test_four_album_completes_ranking_from_previous_choices():
    album_ids = [1, 2, 3, 4]

    choices = {
        frozenset((1, 2)): 1,
        frozenset((2, 3)): 3,
        frozenset((1, 3)): 3,
        frozenset((2, 4)): 4,
        frozenset((1, 4)): 1,
    }

    result = next_step(album_ids, choices)

    assert result == ("done", [3, 1, 4, 2])
