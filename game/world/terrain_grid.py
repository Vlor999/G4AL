"""The ground of a map, indexed ``[row][col]``, and the walking rules it sets: which
tiles a unit can stand on and which steps between neighbours it can take
(``docs/adr/0006-plateaus-cliffs-and-ramps.md``)."""

from __future__ import annotations

from dataclasses import dataclass, field

from game.world.terrain import WALKABLE_TILES, Biome, Elevation, Ramp, Tile, TileType


@dataclass
class Terrain:
    """Tile types, biomes and elevations of a map, and the ramps between elevations."""

    tiles: list[list[TileType]]
    biomes: list[list[Biome]]
    elevation: list[list[Elevation]]
    ramps: list[Ramp] = field(default_factory=list)

    @property
    def cols(self) -> int:
        return len(self.tiles[0])

    @property
    def rows(self) -> int:
        return len(self.tiles)

    def all_tiles(self) -> list[Tile]:
        return [(col, row) for row in range(self.rows) for col in range(self.cols)]

    def contains(self, col: int, row: int) -> bool:
        return 0 <= col < self.cols and 0 <= row < self.rows

    def elevation_at(self, col: int, row: int) -> Elevation:
        return self.elevation[row][col]

    def is_cliff(self, col: int, row: int) -> bool:
        """True when the tile north of this one is higher: the cliff face of that
        higher tile stands here (``docs/tileset.md``)."""
        return row > 0 and self.elevation[row - 1][col] > self.elevation[row][col]

    def is_walkable(self, col: int, row: int) -> bool:
        return (
            self.contains(col, row)
            and self.tiles[row][col] in WALKABLE_TILES
            and not self.is_cliff(col, row)
        )

    def is_near_ramp(self, col: int, row: int) -> bool:
        """True on the bottom, the top and the platform tile of a ramp, and on the tiles
        next to them, where a walk enters or leaves the ramp."""
        return any(
            abs(col - ramp_col) + abs(row - ramp_row) <= 1
            for ramp in self.ramps
            for ramp_col, ramp_row in ramp.tiles
        )

    def can_step(self, origin: Tile, destination: Tile) -> bool:
        """Whether a unit on *origin* can step onto the adjacent *destination*.

        The destination is walkable, and both tiles are at the same elevation, except
        on a ramp: its top leads only to its bottom, at the same elevation, and to its
        platform, one level up (``docs/adr/0002-object-dimensions-and-height-model.md``).
        """
        if not self.is_walkable(*destination):
            return False
        height_gap = abs(self.elevation_at(*origin) - self.elevation_at(*destination))
        ramp = self._ramp_with_top(origin) or self._ramp_with_top(destination)
        if ramp is None:
            return height_gap == 0
        crossings = ({ramp.top, ramp.bottom}, {ramp.top, ramp.platform})
        return height_gap <= 1 and {origin, destination} in crossings

    def _ramp_with_top(self, tile: Tile) -> Ramp | None:
        return next((ramp for ramp in self.ramps if ramp.top == tile), None)
