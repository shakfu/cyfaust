"""InterpreterDsp methods raise RuntimeError, not segfault, on a freed instance.

An instance is freed by delete() or by delete_all_dsp_factories(). Each case
runs in a subprocess so a regression shows up as a crash exit code instead of
killing the test session.
"""

import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
LIBS = str(PROJECT_ROOT / "resources" / "libraries")
DSP = 'import("stdfaust.lib"); process = os.osc(440)*0.1;'

KILLERS = {
    "delete": "d.delete()\n",
    "delete_all": "delete_all_dsp_factories()\n",
}

CALLS = {
    "get_numinputs": "d.get_numinputs()",
    "get_numoutputs": "d.get_numoutputs()",
    "get_samplerate": "d.get_samplerate()",
    "init": "d.init(44100)",
    "instance_init": "d.instance_init(44100)",
    "instance_constants": "d.instance_constants(44100)",
    "instance_reset_user_interface": "d.instance_reset_user_interface()",
    "instance_clear": "d.instance_clear()",
    "clone": "d.clone()",
    "build_user_interface": "d.build_user_interface()",
    "params": "d.params()",
    "get_param": "d.get_param('x')",
    "control": "d.control()",
    "frame": "d.frame(np.zeros(1, np.float32), np.zeros(1, np.float32))",
    "compute": "d.compute(4, np.zeros((1, 4), np.float32), np.zeros((1, 4), np.float32))",
    "compute_timestamped": (
        "d.compute_timestamped(0.0, 4, np.zeros((1, 4), np.float32), "
        "np.zeros((1, 4), np.float32))"
    ),
    "metadata": "d.metadata()",
}


def _run(killer: str, call: str) -> subprocess.CompletedProcess:
    src = (
        "import gc\n"
        "import numpy as np\n"
        "try:\n"
        "    from cyfaust.interp import create_dsp_factory_from_string, delete_all_dsp_factories\n"
        "except ImportError:\n"
        "    from cyfaust.cyfaust import create_dsp_factory_from_string, delete_all_dsp_factories\n"
        f"f = create_dsp_factory_from_string('lt', {DSP!r}, '-I', {LIBS!r})\n"
        "d = f.create_dsp_instance(); d.init(44100); d.params()\n"
        + killer
        + "try:\n"
        f"    {call}\n"
        "except RuntimeError as e:\n"
        "    assert 'deleted' in str(e), e\n"
        "    print('RAISED')\n"
    )
    return subprocess.run(
        [sys.executable, "-c", src],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("killer", KILLERS)
def test_freed_instance_raises(killer, call):
    r = _run(KILLERS[killer], CALLS[call])
    assert r.returncode == 0, f"rc={r.returncode}\nSTDERR:\n{r.stderr}"
    assert "RAISED" in r.stdout


def test_driver_keeps_dsp_alive():
    try:
        from cyfaust.interp import RtAudioDriver, create_dsp_factory_from_string
    except ImportError:
        from cyfaust.cyfaust import RtAudioDriver, create_dsp_factory_from_string
    import gc
    import weakref

    d = create_dsp_factory_from_string("lt", DSP, "-I", LIBS).create_dsp_instance()
    driver = RtAudioDriver(44100, 512)
    driver.set_dsp(d)
    ref = weakref.ref(d)
    del d
    gc.collect()
    assert ref() is not None
