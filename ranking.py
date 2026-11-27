def next_step(album_ids: list[int], choices: dict[frozenset[int], int]) -> tuple:

    if len(album_ids) == 2 or len(album_ids) == 3:
        winner = choices.get(frozenset((album_ids[0], album_ids[1])))
        if winner is None:
            return ("compare", album_ids[0], album_ids[1])
        elif winner == album_ids[0]:
            return ("done", [album_ids[0], album_ids[1]])
        elif winner == album_ids[1]:
            return ("done", [album_ids[1], album_ids[0]])
    else:
        return ("done", album_ids)
