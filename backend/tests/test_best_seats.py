"""The suggestion rules, checked without a database."""

from app.services.best_seats import Hall, Spot, explain, suggest

HALL = Hall(rows=10, columns=11)


def spots(*rows: str, prices: dict[int, int] | None = None) -> list[Spot]:
    """Each row is drawn as text: "o" is a free seat, anything else is not."""
    return [
        Spot(f"{r}-{c}", chr(65 + r), c + 1, r, c, (prices or {}).get(r, 100))
        for r, row in enumerate(rows)
        for c, cell in enumerate(row)
        if cell == "o"
    ]


def labels(groups) -> list[list[str]]:
    return [[spot.label for spot in group] for group in groups]


def test_one_seat_is_central_and_two_thirds_back():
    groups = suggest(HALL, spots(*["o" * 11] * 10), 1)
    assert labels(groups) == [["G6"]]
    assert explain(HALL, groups) == (
        "The best free seat: row G is in the middle of the hall, "
        "about two-thirds back from the screen."
    )


def test_a_group_sits_together_around_the_middle():
    assert labels(suggest(HALL, spots(*["o" * 11] * 10), 3)) == [["G5", "G6", "G7"]]


def test_taken_seats_and_aisles_are_never_bridged():
    rows = ["." * 11] * 6 + ["ooox.oooooo"] + ["." * 11] * 3
    assert labels(suggest(HALL, spots(*rows), 3)) == [["G6", "G7", "G8"]]
    assert labels(suggest(HALL, spots("oo.oo"), 2)) in ([["A1", "A2"]], [["A4", "A5"]])


def test_a_group_splits_only_when_no_block_is_long_enough():
    rows = ["." * 11] * 6 + ["ooo.ooo.ooo", "...oooo...."] + ["." * 11] * 2
    assert labels(suggest(HALL, spots(*rows), 4)) == [["H4", "H5", "H6", "H7"]]
    groups = suggest(HALL, spots(*rows), 6)
    assert [len(group) for group in groups] == [4, 2]
    assert explain(HALL, groups).startswith(
        "No 6 seats are free side by side, so this splits you into 4 and 2. For the first group,"
    )


def test_nobody_is_left_alone_if_that_can_be_avoided():
    rows = ["ooo.ooo", "ooo.ooo"]
    sizes = [len(group) for group in suggest(Hall(2, 7), spots(*rows), 4)]
    assert sizes == [2, 2]


def test_equally_good_seats_go_to_the_cheaper_one():
    # In a 7-row hall the ideal is row 4, so rows 3 and 5 are equally far away.
    rows = ["...", "...", "...", "ooo", "...", "ooo", "..."]
    hall = Hall(7, 3)
    assert labels(suggest(hall, spots(*rows, prices={3: 300, 5: 200}), 1)) == [["F2"]]
    assert labels(suggest(hall, spots(*rows, prices={3: 200, 5: 300}), 1)) == [["D2"]]


def test_the_reason_is_honest_about_poor_seats():
    groups = suggest(HALL, spots("..........o"), 1)
    assert "towards the right side, nearer the screen than the ideal row" in explain(HALL, groups)


def test_a_single_column_hall_works():
    assert labels(suggest(Hall(3, 1), spots("o", "o", "o"), 1)) == [["B1"]]
