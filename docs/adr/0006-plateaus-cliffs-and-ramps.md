# 0006. Plateaus, cliffs and ramps

## Context

[ADR 0002](0002-object-dimensions-and-height-model.md) set the height model: a tile
`elevation` in tiles, ramps as the only way between levels, and the pathfinding edge
rule. [ADR 0003](0003-biome-map-generation.md) kept every tile at elevation 0. Issue
#129 adds two levels above the ground. The Tiny Swords tileset limits the shapes a
map can have (`docs/tileset.md`): cliff faces only look south, a one-level cliff takes
two rows, a land drop is one level at most, and a ramp is a two-tile pair beside a
platform's bottom corner.

## Decision

- **Levels.** `Elevation` (`game/world/terrain.py`) is `GROUND` 0, `PLATEAU` 1 or
  `HIGH_PLATEAU` 2. Water, the lakes and their shores stay at 0.
- **Hills.** `game/world/plateaus.py` raises `PLATEAU_COUNT` (2) hills after the fords
  are open. A hill is a rectangular plateau of 5 to 7 × 5 to 6 tiles with a high
  plateau of 2 to 3 × 2 to 3 tiles on top. A plateau goes where at least half its
  tiles are highland, which keeps hills on highland first without needing a whole
  highland rectangle. A rectangle draws with the 16 tileset shapes alone.
- **A hill wherever room exists.** When neither random size finds room, the generator
  tries one more hill of the smallest size, 5 × 5, first with half its tiles highland,
  then a quarter, then any land (`FALLBACK_PLATEAU_HIGHLAND_SHARES`). The margins, the
  lakes and the home meadow keep their rules, so a map whose lakes and meadow leave no
  room stays flat. Among seeds 0 to 999 of the default 30 × 20 map, only 318 and 381
  stay flat; every map the tests generate, seeds 0 to 99, gets a hill with both levels.
- **Surface.** A raised area has one surface: when it rises, all its tiles take the
  biome most of them had (highland when it is among the tied ones, otherwise the tied
  biome met first row by row) and its dirt turns to grass. No biome
  border or dirt patch crosses a plateau edge; the ground keeps its own.
- **Margins.** Every raised area keeps ground of the level below around it: one tile
  west, east and north, two tiles south. The first southern row holds the cliff face,
  the second is where the ramp lands. The margin of a plateau keeps out the lakes, the
  home meadow (`HOME_MEADOW_RADIUS`) and the other hills. A high plateau sits inside
  its plateau with the same margins, so a level-2 tile always has level 1 all around
  it, and land never drops two levels.
- **Edges.** The south edge of an area is a cliff: the tile below it, at the lower
  level, holds the face and is not walkable (`Terrain.is_cliff`: the tile to the north
  is higher). The west, east and north edges have no face. The client draws them with
  the edge shapes of the elevated ground over the lower ground, and the edge rule
  alone keeps units from crossing them. No north, east or west edge touches water,
  because lakes stay out of the margins.
- **Ramps.** Each raised area gets one ramp, on the west or east side of its bottom
  row, drawn from the shared rng. `Ramp` holds the bottom tile and the side. Its top
  tile is one row up, both at the lower level, and the platform tile is the area's
  corner next to the top. No ramp tile lies on the map border: only a side whose ramp
  column stays inside the map is drawn, and an area with no such side is not a
  candidate. A step between equal elevations is allowed, except that a
  ramp top only leads to its bottom and to its platform, one level up
  (`Terrain.can_step`). The tile north of a ramp top is never at the platform level,
  so the tileset's optional backdrop behind a ramp is never needed.
- **Reachability.** The margins leave a walkable ring around every area and its ramp
  links the ring to the area, so a hill cuts no land off and every walkable tile stays
  reachable from the storage hut. The ford pass of ADR 0003 runs before the hills,
  while every tile is still at elevation 0. Trees and rocks could still close a ring
  one tile wide, so spawning checks the walk as a pawn plans it, through no resource
  but its goal. While a ramp platform or a raised tree or rock cannot be reached from
  the hut, the trees and rocks on the shortest way to it are removed
  (`_clear_ways_up` in `game/spawning.py`).
- **One step rule.** `find_path`, the fauna (which now walk with `find_path` too, see
  #118), the shore search and the reachability pass of the generator all step with
  `can_step`. A shore tile is at the elevation of its water.
- **What stands on a hill.** Trees, rocks, sheep, fields and houses may stand on a
  plateau. No resource spawns, and no field or house is placed, on the bottom, top or
  platform tile of a ramp or on a tile next to them, where a walk enters or leaves the
  ramp (`Terrain.is_near_ramp`). A house footprint lies on one elevation, and a pawn
  builds it from the nearest tile one step from the footprint, so at its level, that it
  can walk to. When it can reach none, it says so and spends no wood or stone. A sheep never
  spawns on a cliff face. Fields and houses the player orders later can still close a
  way, as they already can on the ground.
- **Drawing.** The state sends `map.elevation` and `map.ramps` (`docs/api.md`).
  `static/terrain_tiles.js` picks the pieces in the draw order of `docs/tileset.md`:
  flat ground on every land tile, then for each level its shadows, its elevated
  ground, its cliff faces and its ramps. Each tile keeps the colour sheet of its biome
  and terrain at every level; a face takes the sheet of the tile above it, a ramp the
  sheet of its platform. A plateau's top is drawn in its own tiles, as the tileset
  intends, so a unit stands in the cell of its tile with no vertical offset and the
  state carries no unit elevation.

## Considered options

- Hill shapes grown from the highland region: closer to the biome borders, but every
  notch and one-tile neck would need a rule to stay drawable and reachable.
- A ramp top at the platform level: the step rule would need no ramp case, but the
  tile below the top would be a cliff with an exception, and the client would have to
  take the top out of the elevated layer.
- Shifting units up by their elevation: it fits a grid of ground footprints, but the
  tileset draws a plateau's surface in its own cells, and a click would then miss the
  tile it shows.

## Consequences

Seed 42 shows two hills on the western highland, each with a level-1 and a level-2
ramp (`tests/test_map_generation.py`). Hills draw from the rng after the fords, so
spawning and fauna draw different numbers than before: the seeded wander legs in
`tests/test_fauna.py` were updated. Since issue #146 both hills are highland all
over: their 18 meadow and 8 forest tiles turned highland, and the resources rolled on
them went from 4 rocks and 2 trees to 3 rocks and 1 tree, with the gold rock on top
kept. Elevation and ramps stay the same for a seed, but a hill that rolls fewer rocks
also rolls fewer gold draws, which moves the later draws: ground resources and spawn
positions shift too. The flat ground is now autotiled too, with rounded borders at
the water, and the light checkerboard over the grass is gone. Water foam, shown in
the tileset guide, is not drawn yet. Line of sight (ADR 0002) still ignores
elevation: archers keep their targeting.
