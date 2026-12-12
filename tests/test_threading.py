"""Thread-safety tests, for GIL and free-threaded builds.

Each scenario runs in a fresh interpreter: a regression is a crash, which would
otherwise take down the pytest process.
"""

import subprocess
import sys
import sysconfig
import textwrap
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
FREE_THREADED = bool(sysconfig.get_config_var("Py_GIL_DISABLED"))

PRELUDE = """
import threading
import numpy as np
try:
    from cyfaust.interp import (create_dsp_factory_from_string,
                                delete_all_dsp_factories)
    from cyfaust.box import box_context, box_par, box_real, box_seq, box_wire, to_string
    from cyfaust.box import box_add_op
except ImportError:
    from cyfaust.cyfaust import (create_dsp_factory_from_string,
                                 delete_all_dsp_factories, box_context, box_par,
                                 box_real, box_seq, box_wire, to_string, box_add_op)

def run_threads(target, n, *args):
    errors = []
    def wrap(i):
        try:
            target(i, *args)
        except BaseException as e:
            errors.append(e)
    ts = [threading.Thread(target=wrap, args=(i,)) for i in range(n)]
    for t in ts: t.start()
    for t in ts: t.join()
    if errors:
        raise errors[0]

def render(dsp, frames=16):
    ins = np.zeros((max(dsp.get_numinputs(), 1), frames), dtype=np.float32)
    outs = np.zeros((dsp.get_numoutputs(), frames), dtype=np.float32)
    dsp.compute(frames, ins, outs)
    return outs
"""


def _run(body: str) -> subprocess.CompletedProcess:
    src = PRELUDE + textwrap.dedent(body)
    return subprocess.run(
        [sys.executable, "-c", src],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )


SCENARIOS = {
    # A string compile allocates and frees libfaust's global state; before the
    # lock it freed the state under another thread's box context (SIGSEGV).
    "context_vs_string_compile": """
        stop = threading.Event()
        def compiler():
            while not stop.is_set():
                create_dsp_factory_from_string("t", "process = _ * 0.5;")
        t = threading.Thread(target=compiler); t.start()
        try:
            for i in range(200):  # long enough for GIL switches (5 ms interval)
                with box_context():
                    for j in range(50):
                        b = box_seq(box_par(box_wire(), box_real(float(j))), box_add_op())
                        assert "+" in to_string(b, False, 256)
        finally:
            stop.set(); t.join()
    """,
    "parallel_string_compiles": """
        def work(i):
            for k in range(5):
                f = create_dsp_factory_from_string(f"c{i}_{k}", f"process = {i}.{k};")
                d = f.create_dsp_instance(); d.init(44100)
                assert np.allclose(render(d), float(f"{i}.{k}"))
        run_threads(work, 8)
    """,
    "parallel_instances_one_factory": """
        f = create_dsp_factory_from_string("shared", "process = 0.25;")
        def work(i):
            for k in range(50):
                d = f.create_dsp_instance(); d.init(44100)
                c = d.clone(); c.init(44100)
                assert np.allclose(render(c), 0.25)
                del d, c
        run_threads(work, 8)
    """,
    "delete_all_vs_creation": """
        stop = threading.Event()
        def creator():
            while not stop.is_set():
                f = create_dsp_factory_from_string("x", "process = 1;")
                d = f.create_dsp_instance()
                try:
                    d.init(44100)
                except RuntimeError:
                    pass  # delete_all freed it first
        t = threading.Thread(target=creator); t.start()
        try:
            for _ in range(200):
                delete_all_dsp_factories()
        finally:
            stop.set(); t.join()
    """,
    "delete_vs_compute": """
        f = create_dsp_factory_from_string("dc", "process = 0.5;")
        for _ in range(50):
            d = f.create_dsp_instance(); d.init(44100)
            go = threading.Event()
            def computer():
                go.set()
                try:
                    while True:
                        render(d)
                except RuntimeError:
                    pass  # deleted
            t = threading.Thread(target=computer); t.start()
            go.wait()
            d.delete()
            t.join()
    """,
}


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_threaded_scenario(name):
    r = _run(SCENARIOS[name])
    assert r.returncode == 0, f"{name}: rc={r.returncode}\nSTDERR:\n{r.stderr}"


@pytest.mark.skipif(not FREE_THREADED, reason="needs a free-threaded CPython")
def test_import_keeps_gil_disabled():
    """No cyfaust module turns the GIL back on at import."""
    r = _run("""
        import sys
        import cyfaust
        for m in ("interp", "box", "signal", "common", "player", "cyfaust"):
            try:
                __import__("cyfaust." + m)
            except ImportError:
                pass
        print(sys._is_gil_enabled())
    """)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "False", r.stderr
    assert "global interpreter lock" not in r.stderr
