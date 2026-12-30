import os
import subprocess
from pathlib import Path

import pytest


@pytest.mark.exposure
def test_compose_service_exposure_script() -> None:
    repo = Path(__file__).resolve().parents[1]
    powershell = os.environ.get("POWERSHELL", "powershell")
    result = subprocess.run(
        [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(repo / "security" / "test_exposure.ps1")],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
    )
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    assert result.returncode == 0, "Service exposure check failed. See the output above."
