"""Hills of a new map: a rectangular plateau with a high plateau on top, each reached
by one ramp (``docs/adr/0006-plateaus-cliffs-and-ramps.md``).

Only shapes the tileset can draw come out: a level rises one step above the ground
all around it, its cliff face takes the row south of it, and its ramp stands beside
its bottom corner (``docs/tileset.md``).
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass

from game.settings import (
    FALLBACK_PLATEAU_HIGHLAND_SHARES,
    HIGH_PLATEAU_HEIGHT_RANGE,
    HIGH_PLATEAU_WIDTH_RANGE,
    HOME_MEADOW_RADIUS,
    PLATEAU_COUNT,
    PLATEAU_HEIGHT_RANGE,
    PLATEAU_MIN_HIGHLAND_SHARE,
    PLATEAU_WIDTH_RANGE,
)
from game.world.terrain import Biome, Elevation, Ramp, RampSide, Tile, TileType
from game.world.terrain_grid import Terrain

# Ground left around a raised area, at the level below it: one tile west, east and
# north, two south for the cliff face and the row the ramp lands on.
_SIDE_MARGIN = 1
_SOUTH_MARGIN = 2


@dataclass(frozen=True)
class _Area:
    """Rectangle of tiles, ``left`` and ``top`` included."""

    left: int
    top: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.left + self.width - 1

    @property
    def bottom(self) -> int:
        return self.top + self.height - 1

    def tiles(self) -> list[Tile]:
        return [
            (col, row)
            for row in range(self.top, self.bottom + 1)
            for col in range(self.left, self.right + 1)
        ]

    def with_margin(self) -> _Area:
        """This area and the ground it needs around it."""
        return _Area(
            self.left - _SIDE_MARGIN,
            self.top - _SIDE_MARGIN,
            self.width + 2 * _SIDE_MARGIN,
            self.height + _SIDE_MARGIN + _SOUTH_MARGIN,
        )


def raise_plateaus(rng: random.Random, terrain: Terrain, *, home: Tile) -> None:
    """Raise up to ``PLATEAU_COUNT`` hills away from *home*, on land outside the lakes,
    mostly on highland. When none fits, raise one of the smallest size with less and
    less highland, so a map gets a hill wherever the room exists. Every tile walkable
    before stays reachable."""
    taken: set[Tile] = set()
    for _ in range(PLATEAU_COUNT):
        size = (rng.randint(*PLATEAU_WIDTH_RANGE), rng.randint(*PLATEAU_HEIGHT_RANGE))
        _raise_hill(rng, terrain, size=size, home=home, taken=taken)
    smallest = (PLATEAU_WIDTH_RANGE[0], PLATEAU_HEIGHT_RANGE[0])
    for share in FALLBACK_PLATEAU_HIGHLAND_SHARES:
        if taken:
            return
        _raise_hill(rng, terrain, size=smallest, home=home, taken=taken, highland_share=share)


def _raise_hill(
    rng: random.Random,
    terrain: Terrain,
    *,
    size: tuple[int, int],
    home: Tile,
    taken: set[Tile],
    highland_share: float = PLATEAU_MIN_HIGHLAND_SHARE,
) -> None:
    """Raise a hill of *size* (width, height) on a free area, if one is left."""
    candidates = [
        area
        for area in _areas_of_size(terrain, size)
        if _can_rise(terrain, area, home=home, taken=taken)
        and _ramp_sides(terrain, area)
        and _highland_share(terrain, area) >= highland_share
    ]
    if not candidates:
        return
    plateau = rng.choice(candidates)
    taken.update(plateau.with_margin().tiles())
    _raise_area(rng, terrain, area=plateau, level=Elevation.PLATEAU)
    high_plateau = _choose_high_area(rng, plateau)
    _raise_area(rng, terrain, area=high_plateau, level=Elevation.HIGH_PLATEAU)


def _areas_of_size(terrain: Terrain, size: tuple[int, int]) -> list[_Area]:
    """Every area of *size* (width, height) whose margin fits inside the map."""
    width, height = size
    return [
        _Area(left, top, width, height)
        for top in range(_SIDE_MARGIN, terrain.rows - _SOUTH_MARGIN - height + 1)
        for left in range(_SIDE_MARGIN, terrain.cols - _SIDE_MARGIN - width + 1)
    ]


def _can_rise(terrain: Terrain, area: _Area, *, home: Tile, taken: set[Tile]) -> bool:
    footprint = area.with_margin().tiles()
    return not any(_is_kept_low(terrain, tile, home=home, taken=taken) for tile in footprint)


def _highland_share(terrain: Terrain, area: _Area) -> float:
    highland = sum(terrain.biomes[row][col] is Biome.HIGHLAND for col, row in area.tiles())
    return highland / (area.width * area.height)


def _is_kept_low(terrain: Terrain, tile: Tile, *, home: Tile, taken: set[Tile]) -> bool:
    """Lakes, the home meadow and the other hills stay on the ground."""
    col, row = tile
    near_home = (col - home[0]) ** 2 + (row - home[1]) ** 2 <= HOME_MEADOW_RADIUS**2
    return near_home or tile in taken or terrain.biomes[row][col] is Biome.LAKE


def _choose_high_area(rng: random.Random, plateau: _Area) -> _Area:
    """An area inside *plateau* that leaves the plateau's margin around it."""
    room_width = plateau.width - 2 * _SIDE_MARGIN
    room_height = plateau.height - _SIDE_MARGIN - _SOUTH_MARGIN
    width = min(rng.randint(*HIGH_PLATEAU_WIDTH_RANGE), room_width)
    height = min(rng.randint(*HIGH_PLATEAU_HEIGHT_RANGE), room_height)
    left = rng.randint(plateau.left + _SIDE_MARGIN, plateau.right - _SIDE_MARGIN - width + 1)
    top = rng.randint(plateau.top + _SIDE_MARGIN, plateau.bottom - _SOUTH_MARGIN - height + 1)
    return _Area(left, top, width, height)


def _raise_area(rng: random.Random, terrain: Terrain, *, area: _Area, level: Elevation) -> None:
    """Lift *area* to *level*, give it one surface and put a ramp beside one of its
    bottom corners."""
    surface = _surface_biome(terrain, area)
    for col, row in area.tiles():
        terrain.elevation[row][col] = level
        terrain.biomes[row][col] = surface
        if terrain.tiles[row][col] is TileType.DIRT:
            terrain.tiles[row][col] = TileType.GRASS
    side = rng.choice(_ramp_sides(terrain, area))
    terrain.ramps.append(Ramp(bottom=(_ramp_column(area, side), area.bottom + 1), side=side))


def _surface_biome(terrain: Terrain, area: _Area) -> Biome:
    """The biome most of *area*'s tiles have: highland when it is among the tied ones,
    otherwise the tied biome met first row by row. A raised area has one surface, so no
    biome border or dirt patch crosses its edge."""
    counts = Counter(terrain.biomes[row][col] for col, row in area.tiles())
    return max(counts, key=lambda biome: (counts[biome], biome is Biome.HIGHLAND))


def _ramp_sides(terrain: Terrain, area: _Area) -> list[RampSide]:
    """The sides of *area* whose ramp stays off the map border: no ramp climbs from
    the map edge."""
    return [side for side in RampSide if 0 < _ramp_column(area, side) < terrain.cols - 1]


def _ramp_column(area: _Area, side: RampSide) -> int:
    return area.left - 1 if side is RampSide.WEST else area.right + 1
