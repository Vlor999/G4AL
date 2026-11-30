"""Surface of the hills raised on a hand-built terrain: one biome, no dirt, ground kept."""

import random
from collections import Counter

import pytest

from game.world.plateaus import raise_plateaus
from game.world.terrain import Biome, Elevation, Tile, TileType
from game.world.terrain_grid import Terrain

FAR_HOME = (1000, 1000)
LAND_BIOMES = (Biome.MEADOW, Biome.FOREST, Biome.HIGHLAND)


def patchwork_terrain(seed: int) -> Terrain:
    """A 30 × 20 terrain whose tiles draw a land biome and grass or dirt at random."""
    rng = random.Random(seed)
    cols, rows = 30, 20
    return Terrain(
        tiles=[
            [rng.choice((TileType.GRASS, TileType.DIRT)) for _ in range(cols)] for _ in range(rows)
        ],
        biomes=[[rng.choice(LAND_BIOMES) for _ in range(cols)] for _ in range(rows)],
        elevation=[[Elevation.GROUND] * cols for _ in range(rows)],
    )


def raised_tiles(terrain: Terrain) -> list[Tile]:
    return [
        (col, row)
        for col, row in terrain.all_tiles()
        if terrain.elevation[row][col] > Elevation.GROUND
    ]


def hills(terrain: Terrain) -> list[set[Tile]]:
    """The raised tiles grouped by hill: margins keep two hills apart."""
    left = set(raised_tiles(terrain))
    groups: list[set[Tile]] = []
    while left:
        stack = [left.pop()]
        group = set(stack)
        while stack:
            col, row = stack.pop()
            for neighbour in ((col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1)):
                if neighbour in left:
                    left.remove(neighbour)
                    group.add(neighbour)
                    stack.append(neighbour)
        groups.append(group)
    return groups


@pytest.mark.parametrize("seed", range(20))
def test_a_hill_takes_the_majority_biome_of_its_tiles_and_loses_its_dirt(seed: int) -> None:
    terrain = patchwork_terrain(seed)
    tiles_before = [list(row) for row in terrain.tiles]
    biomes_before = [list(row) for row in terrain.biomes]

    raise_plateaus(random.Random(seed), terrain, home=FAR_HOME)

    assert hills(terrain)
    for hill in hills(terrain):
        counts = Counter(biomes_before[row][col] for col, row in hill)
        top = max(counts.values())
        assert {terrain.biomes[row][col] for col, row in hill} <= {
            biome for biome, count in counts.items() if count == top
        }
        assert len({terrain.biomes[row][col] for col, row in hill}) == 1
        assert all(terrain.tiles[row][col] is TileType.GRASS for col, row in hill)
    for col, row in terrain.all_tiles():
        if terrain.elevation[row][col] is Elevation.GROUND:
            assert terrain.tiles[row][col] is tiles_before[row][col]
            assert terrain.biomes[row][col] is biomes_before[row][col]


def test_a_hill_tied_between_biomes_turns_highland() -> None:
    # Only a 5 × 5 hill fits, at column 1 or 2; either way forest and highland
    # take ten tiles each, and forest comes first.
    columns = [Biome.MEADOW, Biome.FOREST, Biome.FOREST, Biome.HIGHLAND]
    columns += [Biome.HIGHLAND, Biome.MEADOW, Biome.FOREST, Biome.MEADOW]
    cols, rows = len(columns), 8
    terrain = Terrain(
        tiles=[[TileType.GRASS] * cols for _ in range(rows)],
        biomes=[list(columns) for _ in range(rows)],
        elevation=[[Elevation.GROUND] * cols for _ in range(rows)],
    )

    raise_plateaus(random.Random(0), terrain, home=FAR_HOME)

    assert len(raised_tiles(terrain)) == 25
    assert {terrain.biomes[row][col] for col, row in raised_tiles(terrain)} == {Biome.HIGHLAND}
