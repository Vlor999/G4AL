import pytest

from api.logger import PipelineLogger
from game.fauna.wild_archer import WildArcher
from game.settings import FPS
from server.app import build_engine, peaceful_mode_from_environment
from server.providers import read_startup_models
from tests.fakes import RecordingSpeaker


@pytest.mark.parametrize(
    ("environment", "peaceful"),
    [
        ({}, False),
        ({"G4AL_PEACEFUL": ""}, False),
        ({"G4AL_PEACEFUL": "0"}, False),
        ({"G4AL_PEACEFUL": "False"}, False),
        ({"G4AL_PEACEFUL": "1"}, True),
        ({"G4AL_PEACEFUL": " TRUE "}, True),
        ({"G4AL_PEACEFUL": "true"}, True),
    ],
    ids=["unset", "empty", "zero", "false", "one", "true-spaced-capitalised", "true"],
)
def test_g4al_peaceful_turns_the_peaceful_mode_on_or_off(
    environment: dict[str, str], peaceful: bool
) -> None:
    assert peaceful_mode_from_environment(environment) is peaceful


@pytest.mark.parametrize("value", ["yes", "on", "2"])
def test_an_unknown_g4al_peaceful_value_stops_the_server(value: str) -> None:
    with pytest.raises(SystemExit, match=rf"G4AL_PEACEFUL='{value}' is not one of"):
        peaceful_mode_from_environment({"G4AL_PEACEFUL": value})


@pytest.mark.parametrize("has_enemies", [True, False])
def test_the_built_engine_has_wild_archers_only_with_enemies_and_runs_either_way(
    has_enemies: bool,
) -> None:
    startup = read_startup_models({"MISTRAL_API_KEY": "key"})

    engine = build_engine(
        startup,
        speaker=RecordingSpeaker(),
        pipeline_logger=PipelineLogger(),
        has_enemies=has_enemies,
    )

    for _ in range(FPS):
        engine.tick()

    assert any(isinstance(creature, WildArcher) for creature in engine.fauna) is has_enemies
