"""Initial population of a new game: resources, storage hut, NPCs and fauna."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from game.combat.arrows import Arrow
from game.constants import BUILD_PROGRESS_COMPLETE
from game.fauna.fauna import Fauna
from game.fauna.fauna_spawning import spawn_fauna
from game.fauna.wild_archer import WildArcher
from game.npcs.archer import Archer
from game.npcs.npc import NPC
from game.resources.entities import Resource, Structure, spawn_resources
from game.resources.storage import ResourceStorage
from game.settings import (
    ARCHER_SPAWN_MAX_DISTANCE,
    INITIAL_ARCHER_COUNT,
    INITIAL_PAWN_COUNT,
    INITIAL_SHEEP_COUNT,
    INITIAL_WILD_ARCHER_COUNT,
    PAWN_SPAWN_RADIUS,
    WILD_ARCHER_CORNER_MARGIN,
    WILD_ARCHER_SPAWN_RADIUS,
)
from game.world.clock import WorldClock
from game.world.dimensions import OBJECT_DIMENSIONS, ObjectKind
from game.world.map import GameMap
from game.world.pathfinding import ORTHOGONAL_STEPS, Tile, find_path
from game.world.terrain import Elevation


@dataclass
class SpawnedWorld:
    """The settlement at frame zero.

    ``resources`` includes ``storage_hut``. The lists and the clock are shared by
    reference with the NPCs and creatures that read them: mutate them in place to keep
    those links.
    """

    storage: ResourceStorage
    resources: list[Resource]
    storage_hut: Structure
    npcs: list[NPC] = field(default_factory=list)
    fauna: list[Fauna] = field(default_factory=list)
    arrows: list[Arrow] = field(default_factory=list)
    clock: WorldClock = field(default_factory=WorldClock)


def spawn_world(game_map: GameMap, *, has_enemies: bool = True) -> SpawnedWorld:
    """Populate ``game_map``, drawing from ``game_map.rng``: the built storage hut,
    resources by biome around it, pawns around the map centre, archers around the hut,
    sheep, a cat and, unless ``has_enemies`` is false, a wild archer camp in the
    bottom-right corner."""
    hut_col, hut_row = _storage_hut_origin(game_map)
    storage_hut = Structure(
        hut_col, hut_row, build_progress=BUILD_PROGRESS_COMPLETE, building_type="storage_hut"
    )
    storage_hut.built = True
    resources = spawn_resources(game_map, reserved=set(storage_hut.occupied_tiles))
    resources.append(storage_hut)
    _clear_ways_up(game_map, resources, hut=storage_hut)
    world = SpawnedWorld(ResourceStorage(), resources, storage_hut)

    entity_tiles = _occupied_entity_tiles(resources)
    _spawn_pawns_near_center(world, game_map, entity_tiles=entity_tiles)
    _spawn_archers_near_hut(world, game_map, entity_tiles=entity_tiles)
    world.fauna = spawn_fauna(game_map, resources, sheep_count=INITIAL_SHEEP_COUNT)
    if has_enemies:
        _spawn_wild_archers_in_corner(world, game_map)
    _link_combatants(world)
    return world


def _clear_ways_up(game_map: GameMap, resources: list[Resource], *, hut: Structure) -> None:
    """Drop the trees and rocks that close the walk from *hut* to a ramp platform or to
    a raised resource: those standing on the shortest way to it, crossing resources.
    *resources* is changed in place."""
    while True:
        blocked = _occupied_entity_tiles(resources)
        reached = _reachable_tiles(game_map, _tiles_beside(hut), blocked=blocked)
        cut_off = next(
            (
                goal
                for goal in _raised_goals(game_map, resources)
                if not _can_reach(game_map, goal, reached=reached)
            ),
            None,
        )
        if cut_off is None:
            return
        way = set(find_path(game_map, _tiles_beside(hut)[0], goal=cut_off)[:-1])
        kept = [
            resource
            for resource in resources
            if resource is hut or not way.intersection(resource.occupied_tiles)
        ]
        if len(kept) == len(resources):
            return
        resources[:] = kept


def _tiles_beside(structure: Structure) -> list[Tile]:
    footprint = set(structure.occupied_tiles)
    return sorted(
        {
            (col + step_col, row + step_row)
            for col, row in footprint
            for step_col, step_row in ORTHOGONAL_STEPS
        }
        - footprint
    )


def _raised_goals(game_map: GameMap, resources: list[Resource]) -> list[Tile]:
    """Every ramp platform, and every resource above the ground."""
    raised = [
        (resource.col, resource.row)
        for resource in resources
        if game_map.terrain.elevation_at(resource.col, resource.row) > Elevation.GROUND
    ]
    return [ramp.platform for ramp in game_map.ramps] + raised


def _reachable_tiles(game_map: GameMap, starts: list[Tile], *, blocked: set[Tile]) -> set[Tile]:
    reached = {tile for tile in starts if game_map.is_walkable(*tile) and tile not in blocked}
    queue = deque(reached)
    while queue:
        tile = queue.popleft()
        for step_col, step_row in ORTHOGONAL_STEPS:
            neighbour = (tile[0] + step_col, tile[1] + step_row)
            if neighbour in reached or neighbour in blocked:
                continue
            if game_map.can_step(tile, neighbour):
                reached.add(neighbour)
                queue.append(neighbour)
    return reached


def _can_reach(game_map: GameMap, goal: Tile, *, reached: set[Tile]) -> bool:
    """True when *goal* is reached, or one step from a reached tile, as a pawn walks
    onto the tree or rock it was sent to."""
    if goal in reached:
        return True
    return any(
        (goal[0] - step_col, goal[1] - step_row) in reached
        and game_map.can_step((goal[0] - step_col, goal[1] - step_row), goal)
        for step_col, step_row in ORTHOGONAL_STEPS
    )


def _storage_hut_origin(game_map: GameMap) -> tuple[int, int]:
    """Top-left tile of the hut: its footprint is centred on the map's centre column and
    starts on the centre row."""
    half_width = OBJECT_DIMENSIONS[ObjectKind.STORAGE_HUT].footprint_width // 2
    return game_map.cols // 2 - half_width, game_map.rows // 2


def _occupied_entity_tiles(resources: list[Resource]) -> set[tuple[int, int]]:
    return {tile for resource in resources for tile in resource.occupied_tiles}


def _spawn_pawns_near_center(
    world: SpawnedWorld, game_map: GameMap, *, entity_tiles: set[tuple[int, int]]
) -> None:
    center_col, center_row = game_map.cols // 2, game_map.rows // 2
    placed = 0
    for dc in range(-PAWN_SPAWN_RADIUS, PAWN_SPAWN_RADIUS + 1):
        for dr in range(-PAWN_SPAWN_RADIUS, PAWN_SPAWN_RADIUS + 1):
            col, row = center_col + dc, center_row + dr
            if not game_map.is_walkable(col, row) or (col, row) in entity_tiles:
                continue
            x, y = game_map.tile_center(col, row)
            world.npcs.append(
                NPC(
                    x,
                    y,
                    game_map,
                    world.resources,
                    world.storage,
                    hut=world.storage_hut,
                )
            )
            entity_tiles.add((col, row))
            placed += 1
            if placed >= INITIAL_PAWN_COUNT:
                return


def _spawn_archers_near_hut(
    world: SpawnedWorld, game_map: GameMap, *, entity_tiles: set[tuple[int, int]]
) -> None:
    placed = 0
    for col, row in _rings_around(world.storage_hut.col, world.storage_hut.row):
        if not game_map.is_walkable(col, row) or (col, row) in entity_tiles:
            continue
        x, y = game_map.tile_center(col, row)
        world.npcs.append(Archer(x, y, game_map, world.resources, world.storage))
        entity_tiles.add((col, row))
        placed += 1
        if placed >= INITIAL_ARCHER_COUNT:
            return


def _rings_around(center_col: int, center_row: int) -> list[tuple[int, int]]:
    """Tiles on square rings at distance 1 to ``ARCHER_SPAWN_MAX_DISTANCE``, nearest first."""
    tiles: list[tuple[int, int]] = []
    for distance in range(1, ARCHER_SPAWN_MAX_DISTANCE + 1):
        for dc in range(-distance, distance + 1):
            for dr in range(-distance, distance + 1):
                if abs(dc) == distance or abs(dr) == distance:
                    tiles.append((center_col + dc, center_row + dr))
    return tiles


def _spawn_wild_archers_in_corner(world: SpawnedWorld, game_map: GameMap) -> None:
    camp_col = game_map.cols - WILD_ARCHER_CORNER_MARGIN
    camp_row = game_map.rows - WILD_ARCHER_CORNER_MARGIN
    # Only resource origins are avoided here, not every tile of a structure.
    occupied = {(resource.col, resource.row) for resource in world.resources}
    placed = 0
    for dc in range(-WILD_ARCHER_SPAWN_RADIUS, WILD_ARCHER_SPAWN_RADIUS + 1):
        for dr in range(-WILD_ARCHER_SPAWN_RADIUS, WILD_ARCHER_SPAWN_RADIUS + 1):
            col, row = camp_col + dc, camp_row + dr
            if not game_map.is_walkable(col, row) or (col, row) in occupied:
                continue
            x, y = game_map.tile_center(col, row)
            world.fauna.append(WildArcher(x, y, game_map))
            occupied.add((col, row))
            placed += 1
            if placed >= INITIAL_WILD_ARCHER_COUNT:
                return


def _link_combatants(world: SpawnedWorld) -> None:
    for npc in world.npcs:
        if isinstance(npc, Archer):
            npc.link_battlefield(fauna=world.fauna, arrows=world.arrows)
    for creature in world.fauna:
        if isinstance(creature, WildArcher):
            creature.link_battlefield(npcs=world.npcs, arrows=world.arrows, clock=world.clock)
