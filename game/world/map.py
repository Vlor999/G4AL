"""Tile map the NPCs walk on, and the look-ups they use."""

from __future__ import annotations

import random

from game.settings import MAP_COLS, MAP_ROWS, TILE_SIZE
from game.world.map_generation import generate_terrain
from game.world.npc_names import NamePools
from game.world.terrain import Biome, Elevation, Ramp, Tile, TileType
from game.world.terrain_grid import Terrain


class GameMap:
    """Grid of tiles, each with a ``TileType``, a ``Biome`` and an ``Elevation``, and the
    ramps between elevations; ``terrain`` holds them and the walking rules.

    ``rng`` is the random source of the whole game: the terrain, spawning, the NPC
    names (``name_pools``) and the fauna behaviour draw from it, so one seed replays
    the same game. Without ``rng``, one is built from ``seed`` (a fresh one when
    ``seed`` is None).
    """

    def __init__(
        self,
        cols: int = MAP_COLS,
        rows: int = MAP_ROWS,
        *,
        seed: int | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.rng = rng if rng is not None else random.Random(seed)
        self.terrain: Terrain = generate_terrain(self.rng, cols=cols, rows=rows)
        self.name_pools = NamePools(self.rng)

    @property
    def cols(self) -> int:
        return self.terrain.cols

    @property
    def rows(self) -> int:
        return self.terrain.rows

    @property
    def tiles(self) -> list[list[TileType]]:
        return self.terrain.tiles

    @property
    def biomes(self) -> list[list[Biome]]:
        return self.terrain.biomes

    @property
    def elevation(self) -> list[list[Elevation]]:
        return self.terrain.elevation

    @property
    def ramps(self) -> list[Ramp]:
        return self.terrain.ramps

    def contains_tile(self, col: int, row: int) -> bool:
        return self.terrain.contains(col, row)

    def is_walkable(self, col: int, row: int) -> bool:
        return self.terrain.is_walkable(col, row)

    def is_water(self, col: int, row: int) -> bool:
        return self.contains_tile(col, row) and self.tiles[row][col] == TileType.WATER

    def can_step(self, origin: Tile, destination: Tile) -> bool:
        """Whether a unit on *origin* can step onto the adjacent *destination*
        (``Terrain.can_step``)."""
        return self.terrain.can_step(origin, destination)

    def tile_center(self, col: int, row: int) -> tuple[float, float]:
        """Return the world-pixel center of a tile."""
        return col * TILE_SIZE + TILE_SIZE // 2, row * TILE_SIZE + TILE_SIZE // 2

    def world_to_tile(self, x: float, y: float) -> tuple[int, int]:
        """The (col, row) tile that contains the world pixel (*x*, *y*)."""
        return int(x // TILE_SIZE), int(y // TILE_SIZE)
