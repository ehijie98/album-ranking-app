def next_step(album_ids: list[int], choices: dict) -> tuple:
    if len(album_ids) == 2:
        return ("compare", album_ids[0], album_ids[1])
    else:
        return ("done", album_ids)
