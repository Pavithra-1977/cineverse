"""Suggests the best free seats.

Every seat gets a cost from two distances: how far it is from the middle of the hall,
and how far its row is from two-thirds of the way back. Zero is perfect. A group is
kept side by side whenever a long enough block is free.
"""

from dataclasses import dataclass

IDEAL_DEPTH = 2 / 3


@dataclass(frozen=True)
class Spot:
    id: str
    row_label: str
    number: int
    row: int
    column: int
    price_paise: int

    @property
    def label(self) -> str:
        return f"{self.row_label}{self.number}"


@dataclass(frozen=True)
class Hall:
    rows: int
    columns: int

    def across(self, column: float) -> float:
        """-1 is the left wall, 0 the middle and 1 the right wall."""
        middle = (self.columns - 1) / 2
        return (column - middle) / middle if middle else 0.0

    def depth(self, row: float) -> float:
        """Rows away from the ideal, as a share of the hall. Negative is nearer the screen."""
        return (row - (self.rows - 1) * IDEAL_DEPTH) / self.rows

    def cost(self, spot: Spot) -> float:
        return self.across(spot.column) ** 2 + (2 * self.depth(spot.row)) ** 2


def runs(spots: list[Spot]) -> list[list[Spot]]:
    """Free seats that touch each other. An aisle or a taken seat ends a run."""
    found: list[list[Spot]] = []
    for spot in sorted(spots, key=lambda item: (item.row, item.column)):
        last = found[-1][-1] if found else None
        if last and last.row == spot.row and last.column + 1 == spot.column:
            found[-1].append(spot)
        else:
            found.append([spot])
    return found


def best_block(hall: Hall, free: list[Spot], size: int, near: list[Spot]) -> list[Spot]:
    def rank(block: list[Spot]) -> tuple:
        cost = sum(hall.cost(spot) for spot in block) / size
        if near:
            # The rest of a split group should sit close to the first part.
            rows = abs(block[0].row - near[0].row)
            columns = abs(middle(block) - middle(near))
            cost += rows / hall.rows + columns / hall.columns
        return round(cost, 6), sum(s.price_paise for s in block), block[0].row, block[0].column

    blocks = [
        run[start : start + size] for run in runs(free) for start in range(len(run) - size + 1)
    ]
    return min(blocks, key=rank)


def middle(block: list[Spot]) -> float:
    return sum(spot.column for spot in block) / len(block)


def suggest(hall: Hall, free: list[Spot], count: int) -> list[list[Spot]]:
    """One block, or several when no block is long enough. Needs at least count free seats."""
    groups: list[list[Spot]] = []
    left = list(free)
    while count:
        size = min(count, max(len(run) for run in runs(left)))
        # Two pairs are kinder than three together and one person alone.
        if count - size == 1 and size > 2:
            size -= 1
        block = best_block(hall, left, size, groups[0] if groups else [])
        groups.append(block)
        left = [spot for spot in left if spot not in block]
        count -= size
    return groups


def explain(hall: Hall, groups: list[list[Spot]]) -> str:
    first = groups[0]
    across, depth = hall.across(middle(first)), hall.depth(first[0].row)
    side = "left" if across < 0 else "right"
    if abs(across) <= 0.2:
        where = "in the middle of the hall"
    elif abs(across) <= 0.55:
        where = f"a little to the {side} of the middle"
    else:
        where = f"towards the {side} side"
    if abs(depth) <= 0.12:
        far = "about two-thirds back from the screen"
    elif depth < 0:
        far = "nearer the screen than the ideal row"
    else:
        far = "further back than the ideal row"
    place = f"row {first[0].row_label} is {where}, {far}"
    if len(groups) == 1:
        kind = "The best free seat" if len(first) == 1 else f"The best {len(first)} seats together"
        return f"{kind}: {place}."
    sizes = [str(len(group)) for group in groups]
    split = f"{', '.join(sizes[:-1])} and {sizes[-1]}"
    total = sum(len(group) for group in groups)
    return (
        f"No {total} seats are free side by side, so this splits you into {split}. "
        f"For the first group, {place}."
    )
