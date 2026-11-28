from collections.abc import Iterator, Sequence
from typing import Any, Protocol

import pytest
from loguru import logger

from api.logger import has_event
from game.world.clock import WorldClock
from game.world.map import GameMap
from game.world.terrain import Biome, Elevation, Ramp, TileType
from game.world.terrain_grid import Terrain

_TILE_BY_SYMBOL = {
    ".": TileType.GRASS,
    ":": TileType.DIRT,
    "s": TileType.SAND,
    "~": TileType.WATER,
}


class MapBuilder(Protocol):
    def __call__(
        self, rows: list[str], *, elevation: list[str] | None = None, ramps: Sequence[Ramp] = ()
    ) -> GameMap: ...


LlmEndRecords = list[tuple[str, dict[str, Any]]]


def clock_at(elapsed_frames: int) -> WorldClock:
    """A world clock that has advanced *elapsed_frames* frames."""
    clock = WorldClock()
    for _ in range(elapsed_frames):
        clock.advance()
    return clock


@pytest.fixture
def build_map() -> MapBuilder:
    """Build a meadow GameMap whose tiles are drawn row by row with `_TILE_BY_SYMBOL`.

    *elevation* gives one digit per tile, in the same layout (ground everywhere when
    None); *ramps* are the ramps between those elevations.
    """

    def build(
        rows: list[str], *, elevation: list[str] | None = None, ramps: Sequence[Ramp] = ()
    ) -> GameMap:
        game_map = GameMap(seed=0)
        heights = elevation or ["0" * len(row) for row in rows]
        game_map.terrain = Terrain(
            tiles=[[_TILE_BY_SYMBOL[symbol] for symbol in row] for row in rows],
            biomes=[[Biome.MEADOW] * len(row) for row in rows],
            elevation=[[Elevation(int(digit)) for digit in row] for row in heights],
            ramps=list(ramps),
        )
        return game_map

    return build


@pytest.fixture
def llm_end_records() -> Iterator[LlmEndRecords]:
    """The message and ``extra`` fields of every ``llm_end`` record the sinks keep."""
    records: LlmEndRecords = []
    handler_id = logger.add(
        lambda message: records.append((message.record["message"], message.record["extra"])),
        filter=lambda record: has_event(record) and record["extra"]["event"] == "llm_end",
    )
    yield records
    logger.remove(handler_id)
