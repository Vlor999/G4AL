/* ═══════════════════════════════════════════════════════════════════════════
   G4AL – Terrain autotiling: the tileset piece of every map tile, level by level
   ═══════════════════════════════════════════════════════════════════════════ */

// The pieces and the draw order follow docs/tileset.md: flat ground, then for each
// elevation level its shadows, its elevated ground, its cliff faces and its ramps.
// Elevation and ramps come from the state (map.elevation, map.ramps, docs/api.md).

(function (G) {
    "use strict";

    // Shape of a piece by neighbour mask, N = 8, E = 4, S = 2, W = 1: a bit is set when
    // that neighbour belongs to the same layer (lookup of the community guide).
    const SHAPE_BY_MASK = [
        "ISLAND", "HORIZONTAL_RIGHT", "STRIP_TOP", "TOP_RIGHT",
        "HORIZONTAL_LEFT", "HORIZONTAL_MIDDLE", "TOP_LEFT", "TOP",
        "STRIP_BOTTOM", "BOTTOM_RIGHT", "STRIP_MIDDLE", "RIGHT",
        "BOTTOM_LEFT", "BOTTOM", "LEFT", "CENTER",
    ];
    const NEIGHBOUR_BITS = [[0, -1, 8], [1, 0, 4], [0, 1, 2], [-1, 0, 1]];
    const RAMP_PIECE_BY_SIDE = { west: "LEFT", east: "RIGHT" };

    function shapeOf(isInLayer, col, row) {
        let mask = 0;
        for (const [dc, dr, bit] of NEIGHBOUR_BITS) {
            if (isInLayer(col + dc, row + dr)) mask |= bit;
        }
        return SHAPE_BY_MASK[mask];
    }

    function sameTile(tile, col, row) {
        return tile[0] === col && tile[1] === row;
    }

    // True when a higher tile stands north of (col, row): its cliff face is drawn here.
    G.hasCliffFace = function (map, col, row) {
        return row > 0 && map.elevation[row - 1][col] > map.elevation[row][col];
    };

    // Pieces in draw order. A "tile" piece draws TILESET_TILE `index` on (col, row) from
    // the colour sheet of map tile (sheetCol, sheetRow); a "shadow" piece centres
    // Shadow.png on (col, row).
    G.layOutTerrain = function (map) {
        const { cols, rows, tiles, elevation, ramps } = map;
        const contains = (col, row) => col >= 0 && col < cols && row >= 0 && row < rows;
        const isLand = (col, row) => contains(col, row) && tiles[row][col] !== G.TILE_TYPE.WATER;
        const pieces = [];
        const addTile = (col, row, name, sheetTile) => pieces.push({
            kind: "tile", col, row, index: TILESET_TILE[name], sheetCol: sheetTile[0], sheetRow: sheetTile[1],
        });
        const forEachTile = (visit) => {
            for (let row = 0; row < rows; row++) {
                for (let col = 0; col < cols; col++) visit(col, row);
            }
        };

        // Flat ground runs on past the map edge, so only the water gets a border.
        const isFlat = (col, row) => !contains(col, row) || isLand(col, row);
        forEachTile((col, row) => {
            if (isLand(col, row)) addTile(col, row, "FLAT_" + shapeOf(isFlat, col, row), [col, row]);
        });

        const topLevel = Math.max(0, ...elevation.flat());
        for (let level = 1; level <= topLevel; level++) {
            layOutLevel(level);
        }
        return pieces;

        function layOutLevel(level) {
            const isInLevel = (col, row) => contains(col, row) && elevation[row][col] >= level;
            const isFace = (col, row) => contains(col, row) && !isInLevel(col, row) && isInLevel(col, row - 1);
            const rampsUp = ramps.filter((ramp) => elevation[ramp.platform[1]][ramp.platform[0]] === level);
            const isRampBottom = (col, row) => rampsUp.some((ramp) => sameTile(ramp.bottom, col, row));
            const isRampPlatform = (col, row) => rampsUp.some((ramp) => sameTile(ramp.platform, col, row));

            forEachTile((col, row) => {
                const fallsOnLand = isLand(col, row + 1) && (!contains(col, row + 2) || isLand(col, row + 2));
                if (isInLevel(col, row) && !isInLevel(col, row + 1) && fallsOnLand) {
                    pieces.push({ kind: "shadow", col, row: row + 1 });
                }
            });
            forEachTile((col, row) => {
                if (!isInLevel(col, row)) return;
                const shape = isRampPlatform(col, row) ? "CENTER" : shapeOf(isInLevel, col, row);
                addTile(col, row, "ELEVATED_" + shape, [col, row]);
            });
            forEachTile((col, row) => {
                if (!isFace(col, row)) return;
                const joins = (step) => isFace(col + step, row) || isRampBottom(col + step, row);
                const shape = joins(-1) ? (joins(1) ? "MIDDLE" : "RIGHT") : (joins(1) ? "LEFT" : "NARROW");
                const ground = isLand(col, row) ? "LAND" : "WATER";
                addTile(col, row, `CLIFF_FACE_${shape}_${ground}`, [col, row - 1]);
            });
            for (const ramp of rampsUp) {
                const side = RAMP_PIECE_BY_SIDE[ramp.side];
                addTile(ramp.top[0], ramp.top[1], `RAMP_${side}_TOP`, ramp.platform);
                addTile(ramp.bottom[0], ramp.bottom[1], `RAMP_${side}_BOTTOM`, ramp.platform);
            }
        }
    };

})(window.G4AL);
