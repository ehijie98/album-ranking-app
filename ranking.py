def next_step(album_ids: list[int], choices: dict[frozenset[int], int]) -> tuple:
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
        ranking.insert(lo, album)
    return ("done", ranking)
