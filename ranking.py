def next_step(album_ids: list[int], choices: dict[frozenset[int], int]) -> tuple:

    if len(album_ids) in (2, 3):
        ranking = []
        winner = choices.get(frozenset((album_ids[0], album_ids[1])))
        if winner is None:
            return ("compare", album_ids[0], album_ids[1])

        elif winner == album_ids[0]:
            ranking.extend([album_ids[0], album_ids[1]])

        elif winner == album_ids[1]:
            ranking.extend([album_ids[1], album_ids[0]])

        if len(ranking) == len(album_ids):
            return ("done", ranking)
        else:
            return ("compare", album_ids[2], winner)

    return ("done", album_ids)
