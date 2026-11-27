from ranking import next_step


def test_empty_list_resolves_immediately():
    assert next_step([], {}) == ("done", [])


def test_single_album_resolves_immediately():
    assert next_step([1], {}) == ("done", [1])


def test_two_albums_asked_compare_question():
    statement, a, b = next_step([1, 2], {})
    assert statement == "compare"
    assert {a, b} == {1, 2}
