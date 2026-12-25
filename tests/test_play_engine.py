"""Runs the Node tests of the playground solver (tests/test_play_engine.js)."""
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_play_engine():
    script = Path(__file__).with_name("test_play_engine.js")
    done = subprocess.run(["node", "--test", str(script)], capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-6000:] + done.stderr[-2000:]
