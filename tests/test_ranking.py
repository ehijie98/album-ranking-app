import pytest
import itertools
import random
from ranking import next_step


# -------------- helper functions --------------


def max_comparisons(n: int) -> int:
    """Worst case number of questions for binary insertion of n albums.

    Inserting into a ranked list of size k takes at most
    ceil(log2(k + 1)) comparisons, which equals k.bit_length().
    """
    return sum(k.bit_length() for k in range(1, n))


def simulate(album_ids, true_order):
    """Simulates algorithm logic where (ranking, log) is returned, where log is
    a list of all previously recorded choices and ranking should equal true order (best first)
    """

    position = {album: i for i, album in enumerate(true_order)}
    choices = {}
    log = []
    while True:
        step = next_step(album_ids, choices)
        if step[0] == "done":
            return step[1], log
        _, a, b = step
        pair = frozenset((a, b))
        assert pair not in choices, (
            "asked a question that was previously answered and present in choices"
        )
        winner = a if position[a] < position[b] else b
        choices[pair] = winner
        log.append((a, b, winner))


# -------------- tiny inputs --------------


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


# -------------- correctness checks --------------
def test_three_albums_requests_comparison():
    statement, a, b = next_step([1, 2, 3], {})
    assert statement == "compare"
    assert a in [1, 2, 3]
    assert b in [1, 2, 3]
    assert a != b


def test_three_albums_compares_third_album_after_first_comparison():
    choices = {frozenset((1, 2)): 1}
    result = next_step([1, 2, 3], choices)
    assert result[0] == "compare"
    _, a, b = result
    assert 3 in {a, b}
    assert {a, b}.issubset({1, 2, 3})
    assert a != b


def test_previously_asked_question_is_recognised():
    choices, album_ids = {frozenset((1, 2)): 1, frozenset((1, 3)): 3}, [1, 2, 3]
    result = next_step(album_ids, choices)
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


def test_recovers_every_ordering_of_five():  # simulate complete ranking of 120 different possible combinations
    ids = [1, 2, 3, 4, 5]
    for true_order in itertools.permutations(ids):
        ranking, _ = simulate(ids, list(true_order))
        assert ranking == list(true_order)


def test_recovers_ranking_regardless_of_input_order():
    rng = random.Random(10)  # seed assigned for consistent replication of test
    for _ in range(25):
        ids = list(range(12))
        true_order = ids[:]
        rng.shuffle(true_order)
        input_order = ids[:]
        rng.shuffle(input_order)
        ranking, _ = simulate(input_order, true_order)
        assert ranking == true_order


# -------------- efficiency checks --------------


@pytest.mark.parametrize("n", range(2, 21))
def test_question_count_stays_within_bound(n):
    ids = list(range(n))
    rng = random.Random(n)
    shuffled = ids[:]
    rng.shuffle(shuffled)

    for true_order in (shuffled, ids, list(reversed(ids))):
        _, log = simulate(ids, true_order)
        assert len(log) <= max_comparisons(n)


@pytest.mark.parametrize("n", range(4, 16))
def test_never_asks_the_same_pair_twice(n):
    ids = list(range(n))
    true_order = ids[:]
    random.Random(1).shuffle(true_order)
    _, log = simulate(ids, true_order)
    pairs = [frozenset((a, b)) for a, b, _ in log]
    assert len(pairs) == len(set(pairs))


# -------------- replay properties (these make undo and resume safe) --------------


def test_same_log_gives_same_next_step():
    choices = {frozenset((1, 2)): 2}
    first = next_step([1, 2, 3, 4], choices)
    second = next_step([1, 2, 3, 4], choices)
    assert first == second


def test_replaying_any_prefix_of_the_log_gives_the_same_question():
    ids = list(range(1, 11))
    true_order = ids[:]
    random.Random(7).shuffle(true_order)
    _, log = simulate(ids, true_order)

    for k in range(len(log)):
        prefix = {frozenset((a, b)): w for a, b, w in log[:k]}
        statement, a, b = next_step(ids, prefix)
        assert statement == "compare"
        assert {a, b} == {log[k][0], log[k][1]}


def test_inputs_are_not_mutated():
    ids = [3, 1, 2]
    choices = {frozenset((3, 1)): 3}

    ids_copy, choices_copy = ids[:], dict(choices)

    next_step(ids, choices)

    assert ids == ids_copy
    assert choices == choices_copy


# -------------- robustness --------------


@pytest.mark.parametrize("seed", range(20))
def test_inconsistent_answers_still_finish_with_every_album_once(seed):
    """Random answers must still end, real taste among users is not transitive"""
    rng = random.Random(seed)
    ids = list(range(1, 11))
    choices = {}
    for _ in range(max_comparisons(len(ids)) + 1):
        step = next_step(ids, choices)
        if step[0] == "done":
            assert sorted(step[1]) == ids
            return
        _, a, b = step
        pair = frozenset((a, b))

        assert pair not in choices, "repeated comparison unnecessarily requested"

        choices[pair] = rng.choice((a, b))

    pytest.fail("did not finish within the worst case number of questions")


def test_duplicate_album_ids_are_rejected():
    with pytest.raises(ValueError):
        next_step([1, 2, 2], {})


def test_winner_must_be_one_of_pair():
    choices = {frozenset((1, 2)): 99}
    with pytest.raises(ValueError):
        next_step([1, 2], choices)


def test_unneeded_extra_choices_are_ignored():
    ids = [1, 2, 3]

    needed = {
        frozenset((1, 2)): 1
    }

    with_extra = {
        **needed,
        frozenset((5, 6)): 5
    }

    assert next_step(ids, needed) == next_step(ids, with_extra)