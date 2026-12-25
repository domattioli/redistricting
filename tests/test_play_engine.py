"""Runs the Node tests of the playground: the solver (test_play_engine.js) and what the page draws (test_play_view.js)."""
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("name", ["test_play_engine.js", "test_play_view.js"])
def test_play_engine(name):
    script = Path(__file__).with_name(name)
    done = subprocess.run(["node", "--test", str(script)], capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-6000:] + done.stderr[-2000:]
