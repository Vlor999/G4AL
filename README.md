# G4AL

G4AL (Game For All) is a top-down 2D survival game you play with your voice. Hold a key, speak an order into your microphone, and Mistral's Voxtral model turns the audio into structured actions for your NPCs: chop wood, mine rock, build structures, plant wheat, defend the base. Each NPC has its own personality and answers with a voice line through ElevenLabs text-to-speech.

It was built for the Mistral Worldwide Hackathon 2026. The backend runs locally because hosting Voxtral and ElevenLabs calls for other players would cost too much in API fees.

## Features

| Feature | Details |
|---|---|
| Voice commands | Push-to-talk in the browser. The audio goes to Voxtral, which answers with a function call whose JSON schema lists the game's actions. |
| Text chat | Type an order in the chat panel instead of speaking it; the model answers with the same function call. The chat shows each command and the NPCs' voice lines as text. |
| Model picker | Pick the model that interprets the next order from a list above the chat, among the models whose provider key is set. Push-to-talk works with the models that hear audio (Voxtral). |
| NPC personalities | Each NPC has a name, a personality and an ElevenLabs voice. |
| Survival | Chop wood, mine rock, plant and harvest wheat, build structures, manage hunger. |
| Combat | Archers shoot enemies. Wild archers attack from their camp in a corner of the map. |
| Web UI | A Flask and Socket.IO backend pushes game state to an HTML5 Canvas client at about 60 FPS. |
| Logging | Every voice command and LLM call is logged with timing, cost and token usage (JSONL). |

## Architecture

```
Browser (HTML5 Canvas + Socket.IO)
        |  WebSocket (state push + events)
Flask + Socket.IO server (server/)
        |-- Game engine      map, NPCs, entities, resources, combat   (game/)
        |-- Mistral          text or audio -> structured NPC orders   (api/interpreter.py)
        |-- ElevenLabs TTS   NPC voice line playback                  (api/tts.py)
        `-- Pipeline logger  structured logs                          (api/logger.py)
```

## Setup

You need:

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/)
- A Mistral API key from [console.mistral.ai](https://console.mistral.ai/): required. The server does not start without it.
- Optionally, an ElevenLabs API key from [elevenlabs.io](https://elevenlabs.io/). Without it the NPCs do not speak aloud; their voice lines still show in the chat panel.

```bash
git clone https://github.com/Vlor999/G4AL.git
cd G4AL
make install        # uv sync + pre-commit hooks
cp .env.example .env
```

Put your keys in `.env`:

```dotenv
MISTRAL_API_KEY="your-mistral-api-key"         # required
ELEVENLABS_API_KEY="your-elevenlabs-api-key"   # optional
G4AL_LLM_PROVIDER="mistral"                    # optional, default mistral
G4AL_LLM_MODEL="voxtral-small-latest"          # optional, default: the provider's default model
G4AL_PEACEFUL=0                                # optional, 1 for the peaceful mode (no enemies)
```

`G4AL_LLM_PROVIDER` picks the LLM provider that interprets the orders. `mistral` is the only one today; it needs `MISTRAL_API_KEY`. `G4AL_LLM_MODEL` sets the model the game starts on, by its id in `api/model_catalog.py`; without it the game starts on the provider's default model (`voxtral-small-latest` for Mistral). An unknown id stops the server at startup. The player can then switch models from the picker in the client. A model that does not hear audio hides push-to-talk and leaves the chat as the only input. Adding a provider is described in [docs/architecture.md](docs/architecture.md#adding-an-llm-provider).

## Run

```bash
make run            # same as: uv run python main.py
```

Open http://127.0.0.1:8000 in your browser. The server listens on port 8000 on `127.0.0.1`; to play from another machine, set `G4AL_HOST` to this machine's network address (`G4AL_HOST=192.168.1.20`) and open that address. The server answers only requests addressed to the host it serves (`localhost` and `127.0.0.1` on loopback, the `G4AL_HOST` address otherwise) and coming from the pages it serves itself (`docs/api.md` § Origins).

### Peaceful mode

```bash
make run-peaceful   # same as: G4AL_PEACEFUL=1 uv run python main.py
```

The peaceful mode spawns no wild archer camp, so nobody attacks the settlement: you watch the pawns and archers and give them orders by voice. Everything else is the same: pawns, archers, sheep, the cat, resources and voice orders. Set `G4AL_PEACEFUL=1` (or `true`, any case) in `.env` or on the command line to turn it on; unset, `0` or `false` leave it off, and any other value stops the server at startup. Voice control still needs `MISTRAL_API_KEY` in `.env`: the server does not start without it.

## Controls

| Input | Action |
|---|---|
| WASD or arrow keys | Move the camera |
| Hold G | Push-to-talk: record a voice command |
| Type in the chat panel, press Enter | Give a typed order |
| MODEL list above the chat | Pick the model of the next order |
| Click an NPC | Select it |

Example voice commands:

- "Bob, go chop some wood near the forest"
- "Paul, build a house next to the storage hut"
- "Thomas, plant wheat south of the camp"
- "Archers, defend the base!"

## Project structure

```
main.py             entry point, starts the server
server/
  app.py            loads .env, builds the adapters and the Flask + Socket.IO app, starts the server
  engine.py         GameEngine and its game loop thread
  providers.py      startup model (G4AL_LLM_PROVIDER, G4AL_LLM_MODEL) and the provider interpreters
  model_selection.py the model the next command goes to
  routes.py         HTTP routes and Socket.IO events
  serialization.py  game state -> client JSON
Makefile            install, run, check (format, lint, import contract, types, dead code, tests) and fix targets
pyproject.toml      dependencies
.env.example        environment variable template

api/
  interpreter.py    Mistral: typed text or Voxtral audio -> structured NPC orders
  order_contract.py prompt, answer schema and order parsing shared by every provider
  model_catalog.py  the models the player can pick, with their prices
  tts.py            ElevenLabs text-to-speech
  npc_profiles.py   NPC profiles (name, personality, voice)
  logger.py         pipeline logging, written to logs/

game/
  settings.py          game tuning, in frames and tiles
  constants.py         shared literals
  ports.py             protocols the domain needs from the outside world
  simulation.py        one frame of the world
  spawning.py          initial population: resources, storage hut, NPCs, fauna
  world/
    map.py             tile map and its look-ups
    terrain.py         tile types, biomes, elevations and ramps
    terrain_grid.py    ground grid of a map and its walking rules
    map_generation.py  biome terrain generation
    plateaus.py        hills: plateaus, cliffs and ramps
    pathfinding.py     A* and nearest free tile on the tile grid
    dimensions.py      footprint, height and sprite box of each object kind
    npc_names.py       name pools of pawns, archers and wild archers
    clock.py           frames since the game started
  resources/
    entities.py        trees, rocks, structures, wheat fields
    storage.py         resource storage (wood, stone, gold, wheat)
  combat/
    targeting.py       nearest target and firing tile searches
    arrows.py          arrows in flight
  npcs/
    actions.py         NPC actions and action-machine states
    npc_base.py        shared NPC core: stats, queue, movement, hut trips
    npc.py             pawn action planning
    archer.py          archer combat
  fauna/
    fauna.py           autonomous creatures: idle, graze, wander
    sheep.py           sheep
    cat.py             the cat
    wild_archer.py     hostile red archers
    fauna_spawning.py  fauna placement on a new map
  orders/
    orders.py          voice orders applied to the NPCs
    direct_orders.py   orders given to one NPC with the mouse or an action button
    chat.py            chat messages: the player's commands, the NPCs' voice lines

static/
  game.js           client entry point, Socket.IO, camera
  tileset.js        names and sheet geometry of the tilemap tiles
  terrain_tiles.js  tileset piece of every map tile, level by level
  map_image.js      ground image, bushes and clouds
  renderer.js       canvas rendering
  sprites.js        sprite loading
  input.js          keyboard and mouse input
  ptt.js            browser push-to-talk recording
  ui.js             HUD and overlays
  chat.js           chat panel: model picker, typed orders, commands and voice lines
  assets/           sprite sheets and tilesets

tests/              pytest suite; tests/e2e drives the HTTP routes
docs/               architecture, client/server contract, decisions
```

Contributors and coding agents start with [CLAUDE.md](CLAUDE.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

Sprites and tilesets come from [Pixel Frog on itch.io](https://itch.io/profile/pixelfrog-assets).

## License

[MIT](LICENSE)
