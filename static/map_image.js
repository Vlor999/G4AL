/* ═══════════════════════════════════════════════════════════════════════════
   G4AL – Map image: ground tiles drawn once, decorations and clouds placed
   ═══════════════════════════════════════════════════════════════════════════ */

(function (G) {
    "use strict";

    // Tile codes of the state's map.tiles, mirroring game/world/terrain.py TileType.
    const TILE_TYPE = { GRASS: 0, DIRT: 1, SAND: 2, WATER: 3 };

    // Colours drawn when a tileset image is missing.
    const TILE_COLORS = {
        [TILE_TYPE.GRASS]: "#7cb342",
        [TILE_TYPE.DIRT]: "#a18864",
        [TILE_TYPE.WATER]: "#42a5f5",
    };

    // Ground and decorations per biome (docs/adr/0003-biome-map-generation.md).
    const GRASS_TILESET_BY_BIOME = {
        meadow: "ts_grass", forest: "ts_forest", highland: "ts_highland", lake: "ts_grass",
    };
    const BUSH_ONE_TILE_IN_BY_BIOME = { meadow: 30, forest: 8 };

    G.TILE_TYPE = TILE_TYPE;
    G.mapLayers = { canvas: null, decorations: [], waterRocks: [], clouds: [] };

    // ── Map builder ─────────────────────────────────────────────────────

    G.buildMapImage = function () {
        if (!G.mapCached) return;
        const { cols, rows, tileSize, tiles, biomes } = G.mapCached;
        const sprites = G.sprites;
        const posHash = G.posHash;

        const mapCanvas = document.createElement("canvas");
        mapCanvas.width = cols * tileSize;
        mapCanvas.height = rows * tileSize;
        const mctx = mapCanvas.getContext("2d");
        const decorations = [];
        const waterRocks = [];

        // The colour sheet of a map tile: its terrain, and its biome for grass.
        // The sand shore is drawn as the grass of its biome (decision of issue #140).
        const tilesetAt = (col, row) => {
            const tileType = tiles[row][col];
            if (tileType === TILE_TYPE.GRASS || tileType === TILE_TYPE.SAND) return sprites[GRASS_TILESET_BY_BIOME[biomes[row][col]]] || sprites.ts_grass;
            if (tileType === TILE_TYPE.DIRT) return sprites.ts_dirt;
            return null;
        };

        // Water under every tile: the rounded edges of the ground show it.
        for (let r = 0; r < rows; r++) {
            for (let c = 0; c < cols; c++) {
                const px = c * tileSize;
                const py = r * tileSize;
                if (sprites.water_bg) {
                    mctx.drawImage(sprites.water_bg, px, py, tileSize, tileSize);
                } else {
                    mctx.fillStyle = TILE_COLORS[TILE_TYPE.WATER];
                    mctx.fillRect(px, py, tileSize, tileSize);
                }
                if (tiles[r][c] === TILE_TYPE.WATER && posHash(c + 5, r + 7, 12) === 0) {
                    waterRocks.push({
                        variant: posHash(c, r, 4) + 1,
                        x: px + tileSize / 2,
                        y: py + tileSize / 2,
                    });
                }
            }
        }

        for (const piece of G.layOutTerrain(G.mapCached)) {
            const px = piece.col * tileSize;
            const py = piece.row * tileSize;
            if (piece.kind === "shadow") {
                if (sprites.shadow) mctx.drawImage(sprites.shadow, px - tileSize, py - tileSize, 3 * tileSize, 3 * tileSize);
                continue;
            }
            const tileset = tilesetAt(piece.sheetCol, piece.sheetRow);
            if (tileset) {
                const source = G.locateTilesetTile(piece.index);
                mctx.drawImage(
                    tileset, source.sourceX, source.sourceY, TILESET_TILE_SIZE, TILESET_TILE_SIZE,
                    px, py, tileSize, tileSize,
                );
            } else {
                mctx.fillStyle = TILE_COLORS[tiles[piece.sheetRow][piece.sheetCol]] || TILE_COLORS[TILE_TYPE.GRASS];
                mctx.fillRect(px, py, tileSize, tileSize);
            }
        }

        for (let r = 0; r < rows; r++) {
            for (let c = 0; c < cols; c++) {
                const bushOneTileIn = BUSH_ONE_TILE_IN_BY_BIOME[biomes[r][c]];
                if (tiles[r][c] !== TILE_TYPE.GRASS || !bushOneTileIn || G.hasCliffFace(G.mapCached, c, r)) continue;
                if (posHash(c + 1, r + 3, bushOneTileIn) !== 0) continue;
                decorations.push({
                    type: "bush",
                    variant: posHash(c, r, 4) + 1,
                    offset: posHash(c + r, r * c, 8),
                    x: c * tileSize + tileSize / 2,
                    y: r * tileSize + tileSize / 2,
                });
            }
        }

        // Floating clouds
        const clouds = [];
        const mapW = cols * tileSize;
        const mapH = rows * tileSize;
        const cloudCount = Math.floor(cols * rows / 40);
        for (let i = 0; i < cloudCount; i++) {
            clouds.push({
                variant: posHash(i, i * 3 + 7, 8) + 1,
                x: posHash(i * 7, i * 13, mapW),
                y: posHash(i * 11, i * 5, mapH),
                speed: 0.15 + posHash(i, i + 99, 100) / 500,
                scale: 0.8 + posHash(i + 3, i * 2, 40) / 100,
            });
        }
        G.mapLayers = { canvas: mapCanvas, decorations, waterRocks, clouds };
    };

})(window.G4AL);
