from ranking import next_step


def test_empty_list_resolves_immediately():
    assert next_step([], {}) == ("done", [])


def test_single_album_resolves_immediately():
    assert next_step([1], {}) == ("done", [1])
