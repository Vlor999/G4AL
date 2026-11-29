"""Biome terrain of generated maps: replay from a seed, regions, plateaus, reachability."""

import random
from collections import deque

import pytest

from game.fauna.wild_archer import WildArcher
from game.npcs.archer import Archer
from game.resources.entities import Rock, Structure, spawn_resources
from game.settings import (
    HOME_MEADOW_RADIUS,
    INITIAL_ARCHER_COUNT,
    INITIAL_PAWN_COUNT,
    INITIAL_WILD_ARCHER_COUNT,
    MAP_COLS,
    MAP_ROWS,
)
from game.spawning import SpawnedWorld, spawn_world
from game.world.map import GameMap
from game.world.terrain import Biome, Elevation, TileType
from server.constants import MAP_SEED

SEEDS = range(8)
MANY_SEEDS = range(100)


def snapshot(world: SpawnedWorld) -> list[tuple[str, int, int]]:
    things = [(resource.kind, resource.col, resource.row) for resource in world.resources]
    things += [(npc.kind, *npc.tile_pos) for npc in world.npcs]
    things += [(creature.kind, *creature.tile_pos) for creature in world.fauna]
    return things


def neighbours_of(tile: tuple[int, int]) -> list[tuple[int, int]]:
    col, row = tile
    return [(col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1)]


def reachable_from(
    game_map: GameMap,
    start: tuple[int, int],
    *,
    blocked: frozenset[tuple[int, int]] = frozenset(),
) -> set[tuple[int, int]]:
    reached = {start}
    queue = deque([start])
    while queue:
        tile = queue.popleft()
        for neighbour in neighbours_of(tile):
            if (
                neighbour not in reached
                and neighbour not in blocked
                and game_map.can_step(tile, neighbour)
            ):
                reached.add(neighbour)
                queue.append(neighbour)
    return reached


def test_the_same_seed_gives_the_same_map_biomes_resources_and_creatures() -> None:
    first, second = GameMap(rng=random.Random(3)), GameMap(rng=random.Random(3))

    assert (first.tiles, first.biomes) == (second.tiles, second.biomes)
    assert (first.elevation, first.ramps) == (second.elevation, second.ramps)
    assert snapshot(spawn_world(first)) == snapshot(spawn_world(second))


def test_map_and_resource_generation_leave_the_global_random_untouched() -> None:
    random.seed(1)
    expected = random.random()
    random.seed(1)

    spawn_resources(GameMap(seed=5))

    assert random.random() == expected


@pytest.mark.parametrize("seed", SEEDS)
def test_every_walkable_tile_is_reachable_from_the_storage_hut(seed: int) -> None:
    game_map = GameMap(seed=seed)

    walkable = {
        (col, row)
        for row in range(game_map.rows)
        for col in range(game_map.cols)
        if game_map.is_walkable(col, row)
    }
    hut = spawn_world(game_map).storage_hut
    assert reachable_from(game_map, (hut.col, hut.row)) == walkable


@pytest.mark.parametrize("seed", SEEDS)
def test_a_generated_map_has_every_biome_and_a_dry_meadow_at_home(seed: int) -> None:
    game_map = GameMap(seed=seed)
    center_col, center_row = MAP_COLS // 2, MAP_ROWS // 2

    assert {biome for row in game_map.biomes for biome in row} == set(Biome)
    assert (game_map.cols, game_map.rows) == (MAP_COLS, MAP_ROWS)
    for row in range(MAP_ROWS):
        for col in range(MAP_COLS):
            if (col - center_col) ** 2 + (row - center_row) ** 2 <= HOME_MEADOW_RADIUS**2:
                assert game_map.biomes[row][col] == Biome.MEADOW
                assert game_map.tiles[row][col] != TileType.WATER
                assert game_map.elevation[row][col] == Elevation.GROUND


@pytest.mark.parametrize("seed", SEEDS)
def test_a_high_plateau_stands_on_a_plateau_all_around(seed: int) -> None:
    game_map = GameMap(seed=seed)

    for row in range(game_map.rows):
        for col in range(game_map.cols):
            if game_map.elevation[row][col] != Elevation.HIGH_PLATEAU:
                continue
            neighbours = [
                game_map.elevation[row + step_row][col + step_col]
                for step_row in (-1, 0, 1)
                for step_col in (-1, 0, 1)
            ]
            assert min(neighbours) >= Elevation.PLATEAU


@pytest.mark.parametrize("seed", SEEDS)
def test_every_step_that_changes_level_goes_from_a_ramp_top_to_its_platform(seed: int) -> None:
    game_map = GameMap(seed=seed)
    ramp_crossings = {frozenset({ramp.top, ramp.platform}) for ramp in game_map.ramps}

    level_changes = set()
    for col, row in game_map.terrain.all_tiles():
        for neighbour in ((col + 1, row), (col, row + 1)):
            if not game_map.contains_tile(*neighbour):
                continue
            next_col, next_row = neighbour
            if game_map.elevation[row][col] == game_map.elevation[next_row][next_col]:
                continue
            if game_map.can_step((col, row), neighbour) or game_map.can_step(neighbour, (col, row)):
                level_changes.add(frozenset({(col, row), neighbour}))
    assert level_changes == ramp_crossings
    assert all(game_map.is_walkable(*tile) for ramp in game_map.ramps for tile in ramp.tiles)


@pytest.mark.parametrize("seed", MANY_SEEDS)
def test_every_map_raises_a_plateau_and_a_high_plateau_with_ramps(seed: int) -> None:
    game_map = GameMap(seed=seed)
    ramp_levels = {
        game_map.elevation[ramp.platform[1]][ramp.platform[0]] for ramp in game_map.ramps
    }

    assert ramp_levels == {Elevation.PLATEAU, Elevation.HIGH_PLATEAU}


@pytest.mark.parametrize("seed", MANY_SEEDS)
def test_resources_leave_a_way_up_to_every_ramp_and_raised_resource(seed: int) -> None:
    game_map = GameMap(seed=seed)
    world = spawn_world(game_map)
    hut = world.storage_hut
    blocked = frozenset(tile for resource in world.resources for tile in resource.occupied_tiles)
    reached = reachable_from(game_map, (hut.col - 1, hut.row), blocked=blocked)

    raised_resources = [
        (resource.col, resource.row)
        for resource in world.resources
        if game_map.elevation[resource.row][resource.col] > Elevation.GROUND
    ]
    goals = [ramp.platform for ramp in game_map.ramps] + raised_resources
    unreachable = [
        goal
        for goal in goals
        if goal not in reached
        and not any(
            neighbour in reached and game_map.can_step(neighbour, goal)
            for neighbour in neighbours_of(goal)
        )
    ]
    assert unreachable == []


@pytest.mark.parametrize("seed", MANY_SEEDS)
def test_no_ramp_climbs_from_the_map_border(seed: int) -> None:
    game_map = GameMap(seed=seed)
    border_cols, border_rows = {0, game_map.cols - 1}, {0, game_map.rows - 1}

    on_border = [
        tile
        for ramp in game_map.ramps
        for tile in ramp.tiles
        if tile[0] in border_cols or tile[1] in border_rows
    ]
    assert on_border == []


def test_the_server_seed_raises_both_plateau_levels_with_ramps() -> None:
    game_map = GameMap(seed=MAP_SEED)
    levels = {height for row in game_map.elevation for height in row}
    ramp_levels = {
        game_map.elevation[ramp.platform[1]][ramp.platform[0]] for ramp in game_map.ramps
    }

    assert levels == set(Elevation)
    assert ramp_levels == {Elevation.PLATEAU, Elevation.HIGH_PLATEAU}


@pytest.mark.parametrize("seed", SEEDS)
def test_spawning_on_a_generated_map_keeps_its_guarantees(seed: int) -> None:
    game_map = GameMap(seed=seed)
    world = spawn_world(game_map)

    archers = [npc for npc in world.npcs if isinstance(npc, Archer)]
    wild_archers = [creature for creature in world.fauna if isinstance(creature, WildArcher)]
    assert len(world.npcs) - len(archers) == INITIAL_PAWN_COUNT
    assert len(archers) == INITIAL_ARCHER_COUNT
    assert len(wild_archers) == INITIAL_WILD_ARCHER_COUNT
    hut_tiles = set(world.storage_hut.occupied_tiles)
    assert not any(
        (resource.col, resource.row) in hut_tiles
        for resource in world.resources
        if not isinstance(resource, Structure)
    )
    ramp_tiles = {tile for ramp in game_map.ramps for tile in ramp.tiles}
    assert not any((resource.col, resource.row) in ramp_tiles for resource in world.resources)


@pytest.mark.parametrize(
    ("kind", "biome", "minimum_share"),
    [
        ("tree", Biome.FOREST, 0.75),
        ("rock", Biome.HIGHLAND, 0.7),
        ("gold", Biome.HIGHLAND, 1.0),
        ("sheep", Biome.MEADOW, 1.0),
    ],
)
def test_resources_and_sheep_spawn_mostly_in_their_biome(
    kind: str, biome: Biome, minimum_share: float
) -> None:
    in_biome = total = 0
    for seed in SEEDS:
        game_map = GameMap(seed=seed)
        world = spawn_world(game_map)
        tiles = [
            (resource.col, resource.row) for resource in world.resources if resource.kind == kind
        ]
        tiles += [
            (resource.col, resource.row)
            for resource in world.resources
            if kind == "gold" and isinstance(resource, Rock) and resource.has_gold
        ]
        tiles += [creature.tile_pos for creature in world.fauna if creature.kind == kind]
        total += len(tiles)
        in_biome += sum(game_map.biomes[row][col] == biome for col, row in tiles)

    assert total > 0
    assert in_biome / total >= minimum_share
