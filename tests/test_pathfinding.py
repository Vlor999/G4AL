import pytest

from game.world.pathfinding import find_nearest_tile, find_path
from game.world.terrain import Ramp, RampSide
from tests.conftest import MapBuilder

Tile = tuple[int, int]

# A plateau on columns 2-3, its cliff face on row 2, and a west ramp up to (2, 1).
HILL_TILES = ["....."] * 4
HILL_ELEVATION = ["00110", "00110", "00000", "00000"]
HILL_RAMP = Ramp(bottom=(1, 2), side=RampSide.WEST)


@pytest.mark.parametrize(
    ("rows", "goal", "expected"),
    [
        (["....."], (4, 0), [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)]),
        (["..~.."], (4, 0), []),
        (["...~"], (3, 0), [(0, 0), (1, 0), (2, 0)]),
        ([".~~", "~~~", "~~~"], (2, 2), []),
    ],
    ids=["straight", "water-wall", "unwalkable-goal-moves-next-to-it", "goal-unreachable"],
)
def test_find_path(
    build_map: MapBuilder,
    rows: list[str],
    goal: tuple[int, int],
    expected: list[tuple[int, int]],
) -> None:
    assert find_path(build_map(rows), (0, 0), goal=goal) == expected


@pytest.mark.parametrize(
    ("start", "goal", "expected"),
    [
        ((0, 0), (0, 3), [(0, 0), (0, 1), (0, 2), (0, 3)]),
        ((1, 3), (2, 1), [(1, 3), (1, 2), (1, 1), (2, 1)]),
        ((2, 1), (1, 3), [(2, 1), (1, 1), (1, 2), (1, 3)]),
        ((3, 3), (2, 1), [(3, 3), (2, 3), (1, 3), (1, 2), (1, 1), (2, 1)]),
        (
            (4, 1),
            (3, 1),
            [(4, 1), (4, 2), (4, 3), (3, 3), (2, 3), (1, 3), (1, 2), (1, 1), (2, 1), (3, 1)],
        ),
        ((0, 1), (2, 1), [(0, 1), (0, 2), (1, 2), (1, 1), (2, 1)]),
    ],
    ids=[
        "same-level",
        "ramp-up",
        "ramp-down",
        "cliff-blocks-the-short-way",
        "plateau-side-is-no-step",
        "ramp-top-is-entered-from-its-bottom-only",
    ],
)
def test_find_path_changes_level_only_through_a_ramp(
    build_map: MapBuilder, start: Tile, goal: Tile, expected: list[Tile]
) -> None:
    game_map = build_map(HILL_TILES, elevation=HILL_ELEVATION, ramps=[HILL_RAMP])

    assert find_path(game_map, start, goal=goal) == expected


@pytest.mark.parametrize(
    ("elevation", "ramps"),
    [
        (["02", "00"], []),
        (["002", "000"], [Ramp(bottom=(1, 1), side=RampSide.WEST)]),
        (["010", "000"], []),
    ],
    ids=["two-level-jump", "two-level-ramp", "no-ramp"],
)
def test_find_path_finds_no_way_up_without_a_one_level_ramp(
    build_map: MapBuilder, elevation: list[str], ramps: list[Ramp]
) -> None:
    columns = len(elevation[0])
    game_map = build_map(["." * columns] * 2, elevation=elevation, ramps=ramps)

    assert find_path(game_map, (0, 1), goal=(columns - 1, 0)) == []


def test_find_path_detours_around_blocked_tiles(build_map: MapBuilder) -> None:
    path = find_path(build_map(["...", "..."]), (0, 0), goal=(2, 0), blocked={(1, 0)})
    assert path == [(0, 0), (0, 1), (1, 1), (2, 1), (2, 0)]


def test_find_path_never_treats_goal_as_blocked(build_map: MapBuilder) -> None:
    path = find_path(build_map(["..."]), (0, 0), goal=(2, 0), blocked={(2, 0)})
    assert path == [(0, 0), (1, 0), (2, 0)]


@pytest.mark.parametrize(
    ("suitable_tiles", "max_radius", "expected"),
    [
        ({(5, 5), (7, 5)}, 3, (5, 5)),
        ({(7, 5), (5, 8)}, 3, (7, 5)),
        ({(9, 5)}, 3, None),
        (set(), 3, None),
    ],
    ids=["origin-suitable", "nearest-first", "beyond-radius", "none-suitable"],
)
def test_find_nearest_tile(
    suitable_tiles: set[tuple[int, int]],
    max_radius: int,
    expected: tuple[int, int] | None,
) -> None:
    found = find_nearest_tile(
        (5, 5), max_radius=max_radius, is_suitable=lambda tile: tile in suitable_tiles
    )
    assert found == expected
