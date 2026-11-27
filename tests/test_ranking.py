from ranking import next_step

def test_empty_list_resolves_immediately():
    assert next_step([], {}) == ("done", [])