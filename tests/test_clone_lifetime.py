"""Lifetime/teardown tests for InterpreterDsp and clone().

Each instance (created or cloned) owns its C++ pointer and holds its factory
strongly; the factory tracks instances weakly so delete_all_dsp_factories() can
free them first. These tests assert that ownership and that teardown is
crash-free across orderings.
"""

import gc
import subprocess
import sys
from pathlib import Path

import pytest

try:
    from cyfaust.interp import create_dsp_factory_from_string, delete_all_dsp_factories
except (ModuleNotFoundError, ImportError):
    from cyfaust.cyfaust import create_dsp_factory_from_string, delete_all_dsp_factories

PROJECT_ROOT = Path(__file__).parent.parent
LIBS = str(PROJECT_ROOT / "resources" / "libraries")
DSP = 'import("stdfaust.lib"); process = os.osc(440)*0.1;'


def _factory():
    return create_dsp_factory_from_string("clonetest", DSP, "-I", LIBS)


def test_clone_is_functional():
    """A clone is a usable DSP with the same I/O shape as its parent."""
    f = _factory()
    d = f.create_dsp_instance()
    d.init(44100)
    c = d.clone()
    c.init(44100)
    assert c.get_numinputs() == d.get_numinputs()
    assert c.get_numoutputs() == d.get_numoutputs()


def test_instance_keeps_factory_alive():
    """A temporary factory must not free the instance it created."""
    d = _factory().create_dsp_instance()
    gc.collect()
    d.init(44100)
    assert d.get_numoutputs() == 1


def test_clone_outlives_parent_and_factory():
    f = _factory()
    d = f.create_dsp_instance()
    c = d.clone().clone()
    del f, d
    gc.collect()
    c.init(44100)
    assert c.get_numoutputs() == 1


def test_clone_is_tracked_by_factory():
    """delete_all_dsp_factories() frees clones too, so they raise, not crash."""
    f = _factory()
    c = f.create_dsp_instance().clone()
    delete_all_dsp_factories()
    with pytest.raises(RuntimeError, match="deleted"):
        c.init(44100)


def test_factory_raises_after_delete_all():
    """A factory freed by delete_all_dsp_factories() raises, not crash."""
    f = _factory()
    delete_all_dsp_factories()
    with pytest.raises(RuntimeError, match="deleted"):
        f.create_dsp_instance()
    with pytest.raises(RuntimeError, match="deleted"):
        f.get_name()


def _run_teardown(scenario: str) -> subprocess.CompletedProcess:
    """Run a clone scenario in a fresh interpreter and return the result.

    The body runs, then the process exits and tears down -- the moment any
    double-free/use-after-free in the factory/instance teardown would surface as
    a non-zero exit code.
    """
    src = (
        "try:\n"
        "    from cyfaust.interp import create_dsp_factory_from_string, delete_all_dsp_factories\n"
        "except ImportError:\n"
        "    from cyfaust.cyfaust import create_dsp_factory_from_string, delete_all_dsp_factories\n"
        f"LIBS = {LIBS!r}\n"
        f"DSP = {DSP!r}\n"
        "f = create_dsp_factory_from_string('ct', DSP, '-I', LIBS)\n"
        "d = f.create_dsp_instance(); d.init(44100)\n"
        + scenario
    )
    return subprocess.run(
        [sys.executable, "-c", src],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize(
    "name,scenario",
    [
        ("plain", "c = d.clone(); c.init(44100)\n"),
        ("clone_of_clone", "c = d.clone().clone(); c.init(44100)\n"),
        ("explicit_delete", "c = d.clone(); c.init(44100); c.delete()\n"),
        ("delete_then_exit", "c = d.clone(); c.delete(); c.delete()\n"),  # idempotent
        ("delete_all", "c = d.clone(); c.init(44100); delete_all_dsp_factories()\n"),
        ("drop_parent", "c = d.clone(); del d\n"),
        ("drop_factory", "c = d.clone(); del f, d\n"),
        ("cycle", "l = [d.clone()]; l.append(l); del d, f, l; import gc; gc.collect()\n"),
    ],
)
def test_clone_teardown_no_crash(name, scenario):
    """Clone teardown is crash-free across orderings (guards the new tracking)."""
    r = _run_teardown(scenario)
    assert r.returncode == 0, f"{name}: rc={r.returncode}\nSTDERR:\n{r.stderr}"
    # __dealloc__ errors are printed, not raised, so rc alone misses them.
    assert "Exception ignored" not in r.stderr, f"{name}:\n{r.stderr}"
