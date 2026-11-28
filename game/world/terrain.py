"""Ground types of a map tile: its terrain, the biome it belongs to, its elevation and
the ramps between elevations."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum

Tile = tuple[int, int]


class TileType(IntEnum):
    GRASS = 0
    DIRT = 1
    SAND = 2
    WATER = 3


WALKABLE_TILES = frozenset({TileType.GRASS, TileType.DIRT, TileType.SAND})


class Biome(StrEnum):
    """Region of the map; it sets the ground drawn and what grows or lives there
    (``docs/adr/0003-biome-map-generation.md``)."""

    MEADOW = "meadow"
    FOREST = "forest"
    HIGHLAND = "highland"
    LAKE = "lake"


class Elevation(IntEnum):
    """Height of a tile's ground in tiles, the unit of
    ``docs/adr/0002-object-dimensions-and-height-model.md``; the levels a map has are
    set in ``docs/adr/0006-plateaus-cliffs-and-ramps.md``."""

    GROUND = 0
    PLATEAU = 1
    HIGH_PLATEAU = 2


class RampSide(StrEnum):
    """Side of the platform a ramp stands on: a west ramp climbs east, an east ramp
    climbs west (``docs/tileset.md``)."""

    WEST = "west"
    EAST = "east"


# Column from a ramp's top to its platform: a west ramp leans on the platform east of it.
_PLATFORM_COLUMN_STEP = {RampSide.WEST: 1, RampSide.EAST: -1}


@dataclass(frozen=True)
class Ramp:
    """The tileset's two-tile ramp: ``top`` over ``bottom``, both on the lower level,
    beside the bottom corner of a platform one level higher. A unit climbs from
    ``bottom`` to ``top``, then steps sideways onto ``platform``."""

    bottom: Tile
    side: RampSide

    @property
    def top(self) -> Tile:
        return self.bottom[0], self.bottom[1] - 1

    @property
    def platform(self) -> Tile:
        """The platform corner tile the ramp leads to, east of a west ramp's top."""
        col, row = self.top
        return col + _PLATFORM_COLUMN_STEP[self.side], row

    @property
    def tiles(self) -> tuple[Tile, Tile, Tile]:
        """Every tile a walk over the ramp crosses: ``bottom``, ``top``, ``platform``."""
        return self.bottom, self.top, self.platform
