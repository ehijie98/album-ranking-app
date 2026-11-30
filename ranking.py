def next_step(album_ids: list[int], choices: dict[frozenset[int], int]) -> tuple:

    if len(album_ids) in (2, 3):
        ranking = []
        first, second = (album_ids[0], album_ids[1])
        winner = choices.get(frozenset((first, second)))
        if winner is None:
            return ("compare", first, second)

        elif winner == first:
            ranking.extend([first, second])

        elif winner == second:
            ranking.extend([second, first])

        if len(ranking) == len(album_ids):
            return ("done", ranking)
        else:
            prev_winner = ranking[0]
            prev_loser = ranking[1]
            third = album_ids[2]
            second_winner = choices.get(frozenset((third, prev_winner)))
            if second_winner is None:
                return ("compare", third, prev_winner)
            elif second_winner == third:
                ranking.insert(0, third)
                return ("done", ranking)
            elif second_winner == prev_winner:
                third_winner = choices.get(frozenset((prev_loser, third)))
                if third_winner == third:
                    ranking.insert(1, third)
                    return ("done", ranking)
                elif third_winner == prev_loser:
                    ranking.append(third)
                    return ("done", ranking)
                return ("compare", prev_loser, third)
    return ("done", album_ids)
