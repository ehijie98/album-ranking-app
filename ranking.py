def next_step(album_ids: list[int], choices: dict[frozenset[int], int]) -> tuple:
    """
    Replay recorded comparisons to rank albums using binary insertion.

    Returns ("compare", album_a, album_b) when a choice is required,
    or ("done", ranked_ids) when all albums have been ranked.

    Does not mutate the supplied albums or choices.
    """

    if len(album_ids) != len(set(album_ids)):
        raise ValueError("album_ids must be unique")

    ranking: list[int] = []

    for album in album_ids:
        lo, hi = 0, len(ranking)
        while lo < hi:
            mid = (lo + hi) // 2
            other = ranking[mid]

            winner = choices.get(frozenset((album, other)))
            if winner is None:
                return ("compare", album, other)  # strict requirement of answer
            if winner == album:
                hi = mid  # album beats other so ranks above it
            elif winner == other:
                lo = mid + 1  # other beats album, so album ranks below it
            else:
                raise ValueError("winner must be one of the compared albums")

        ranking.insert(lo, album)
    return ("done", ranking)
