"""Buffer validation in compute(), compute_timestamped() and frame().

The DSP runs on raw pointers, so a short buffer would be read or written out of
bounds. These tests pin the checks that prevent it. compute() runs on every
built backend; LlvmDsp has no frame() or compute_timestamped().
"""

import numpy as np
import pytest

try:
    from cyfaust.interp import create_dsp_factory_from_string
except (ModuleNotFoundError, ImportError):
    from cyfaust.cyfaust import create_dsp_factory_from_string

# The LLVM factory only exists in a static build compiled with -DLLVM=ON.
try:
    from cyfaust.cyfaust import llvm_create_dsp_factory_from_string
except (ModuleNotFoundError, ImportError):
    llvm_create_dsp_factory_from_string = None

_BACKENDS = [
    pytest.param(create_dsp_factory_from_string, id="interp"),
    pytest.param(
        llvm_create_dsp_factory_from_string,
        id="llvm",
        marks=pytest.mark.skipif(
            llvm_create_dsp_factory_from_string is None,
            reason="LLVM backend not built (needs -DLLVM=ON)",
        ),
    ),
]


def _dsp(create_factory, code):
    # An LLVM instance does not keep its factory alive: return both.
    factory = create_factory("validation", code)
    d = factory.create_dsp_instance()
    d.init(48000)
    return factory, d


@pytest.fixture(params=_BACKENDS)
def backend(request):
    return request.param


@pytest.fixture
def gain(backend):
    """1 input, 1 output, on every built backend."""
    factory, d = _dsp(backend, "process = _ * 0.5;")
    yield d


@pytest.fixture
def source(backend):
    """0 inputs, 1 output, on every built backend."""
    factory, d = _dsp(backend, "process = 0.25;")
    yield d


@pytest.fixture
def interp_gain():
    factory, d = _dsp(create_dsp_factory_from_string, "process = _ * 0.5;")
    yield d


@pytest.fixture
def interp_source():
    factory, d = _dsp(create_dsp_factory_from_string, "process = 0.25;")
    yield d


def _buf(channels, frames, value=0.0):
    return np.full((channels, frames), value, dtype=np.float32)


@pytest.mark.parametrize("method", ["compute", "compute_timestamped"])
@pytest.mark.parametrize(
    "count, ins, outs, match",
    [
        (16, (0, 16), (1, 16), "inputs has 0 channels, the DSP reads 1"),
        (16, (1, 16), (0, 16), "outputs has 0 channels, the DSP writes 1"),
        (16, (1, 8), (1, 16), "inputs hold 8 frames, count is 16"),
        (16, (1, 16), (1, 8), "outputs hold 8 frames, count is 16"),
        (-1, (1, 16), (1, 16), "count must be >= 0"),
    ],
)
def test_compute_rejects_bad_buffers(gain, method, count, ins, outs, match):
    if not hasattr(gain, method):
        pytest.skip(f"{type(gain).__name__} has no {method}()")
    args = (count, _buf(*ins), _buf(*outs))
    if method == "compute_timestamped":
        args = (0.0,) + args
    with pytest.raises(ValueError, match=match):
        getattr(gain, method)(*args)


def test_compute_ignores_extra_channels_and_frames(gain):
    ins = _buf(3, 32, 1.0)
    outs = _buf(2, 32, -1.0)
    gain.compute(16, ins, outs)
    assert np.allclose(outs[0, :16], 0.5)
    assert np.allclose(outs[0, 16:], -1.0)  # past count: untouched
    assert np.allclose(outs[1], -1.0)  # unused channel: untouched


def test_compute_zero_count_is_a_noop(gain):
    outs = _buf(1, 0)
    gain.compute(0, _buf(1, 0), outs)
    assert outs.shape == (1, 0)


def test_source_accepts_no_input_channels(source):
    outs = _buf(1, 16)
    source.compute(16, _buf(0, 16), outs)
    assert np.allclose(outs, 0.25)


def test_frame_rejects_too_few_channels(interp_gain):
    with pytest.raises(ValueError, match="inputs has 0 channels"):
        interp_gain.frame(np.zeros(0, np.float32), np.zeros(1, np.float32))
    with pytest.raises(ValueError, match="outputs has 0 channels"):
        interp_gain.frame(np.zeros(1, np.float32), np.zeros(0, np.float32))


def test_frame_accepts_empty_inputs_for_source(interp_source):
    interp_source.frame(np.zeros(0, np.float32), np.zeros(1, np.float32))
