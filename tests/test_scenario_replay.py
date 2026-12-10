"""Le rejeu hors ligne de la décision (scenario.replay_decisions) reproduit exactement le firmware."""
import pytest

from gestbot.config import classes, load_config
from gestbot.simulation.scenario import analyse, replay_decisions, run_scenario


@pytest.mark.synthetic
def test_replay_matches_firmware_decision():
    cl = {c.name: c for c in classes(load_config())}
    masks = [c.led_mask for c in cl.values()]
    r = run_scenario(duration_s=90.0, seed=5, record_frames=True)
    ev = replay_decisions(r["frame_log"], r["threshold_u8"], masks, cl["AUTRE"].index)
    again = analyse(r["timeline"], ev, 90.0, cl)
    assert again["commands_applied"] == r["commands_applied"]
    assert again["false_actions"] == r["false_actions"] and again["reached_commands"] == r["reached_commands"]
    # une règle plus stricte ne peut qu'enlever des commandes
    strict = replay_decisions(r["frame_log"], 255, masks, cl["AUTRE"].index)
    assert len(strict) <= len(ev)
