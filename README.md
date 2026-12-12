# cyfaust

The cyfaust project provides a minimal, modular, self-contained, cross-platform [cython](https://github.com/cython/cython) wrapper of the [Faust](https://github.com/grame-cncm/faust) DSP language and the [RtAudio](https://github.com/thestk/rtaudio) cross-platform audio driver.

- **Dual Backends**: Interpreter (default, ~8 MB wheel) or LLVM JIT (~35-39 MB wheel, faster execution)

- **Box API**: Fully wrapped with both functional and object-oriented interfaces

- **Signal API**: Fully wrapped with both functional and object-oriented interfaces

- **Platform Support**: macOS, Linux, and Windows

- **Threads**: `compute()` releases the GIL, so separate DSP instances run in parallel

- **Faust Version**: `2.95.5`

- **Documentation**: [cyfaust-docs](https://shakfu.github.io/cyfaust/)

## Installation

To install cyfaust with the faust interpreter backend (default):

```sh
pip install cyfaust
```

To install with the LLVM JIT backend:

```sh
pip install cyfaust-llvm
```

Wheels are published for CPython 3.10-3.14 on the platforms listed in [Platform Support](#platform-support). Other platforms and free-threaded CPython are not supported in this release.

## Features

- Python-oriented cross-platform implementation of the [Faust](https://faustdoc.grame.fr/manual/embedding/) DSP language

- **Two backend options**:

  - **Interpreter** (default): compact ~8 MB wheel, good for development and most use cases

  - **LLVM JIT**: ~35-39 MB wheel with native code compilation for maximum performance

- Wraps the faust interpreter and the rtaudio audio driver, the [faust box api](https://faustdoc.grame.fr/tutorials/box-api/), the [faust signal api](https://faustdoc.grame.fr/tutorials/signal-api/), and faust's sound file players

- Single extension module with statically linked `libfaust`: the whole API imports from `cyfaust`, e.g. `from cyfaust import create_dsp_factory_from_string`

- Self-contained, minimal, and modular design

- Can generate code using the following backends: c++, c, rust, codebox

- Can generate auxiliary files such as SVG block diagrams of DSP

- Dual functional/OO design for box and signal APIs with minimal code duplication

- Implements [Memoryviews](https://cython.readthedocs.io/en/latest/src/userguide/memoryviews.html) for read/write buffer using `numpy` or `array.array`. `compute()` checks that the buffers cover every channel the DSP uses and hold `count` frames, and raises `ValueError` if not

- Runtime UI parameter control: enumerate a DSP's controls and get/set their values by full path or label (`params()`, `get_param()`, `set_param()`)

- Packaged as a self-contained Python wheel

- Command-line interface for common operations

## Quick Start

```python
from cyfaust import create_dsp_factory_from_string, RtAudioDriver
import time

# Define Faust DSP code
code = """
import("stdfaust.lib");
process = os.osc(440);
"""

# Create factory and DSP instance
factory = create_dsp_factory_from_string("osc", code)
dsp = factory.create_dsp_instance()
dsp.init(48000)

# Play through speakers
driver = RtAudioDriver(48000, 256)
driver.init(dsp)
driver.start()
time.sleep(2)
driver.stop()
```

### Runtime parameters

A DSP's UI controls (sliders, buttons, checkboxes, nentries, bargraphs) can be enumerated and driven at runtime:

```python
from cyfaust import create_dsp_factory_from_string

factory = create_dsp_factory_from_string(
    "gain", 'process = _ * hslider("gain", 1, 0, 2, 0.01);'
)
dsp = factory.create_dsp_instance()
dsp.init(48000)

for p in dsp.params():
    print(p.path, p.kind, p.init, p.min, p.max)  # /gain/gain hslider 1.0 0.0 2.0

dsp.set_param("gain", 0.5)   # address by leaf label or full path; takes effect on the next compute
dsp.get_param("gain")        # 0.5
```

Buttons, checkboxes, sliders, and nentries are settable inputs; bargraphs are read-only outputs (`set_param` on one raises `ValueError`, as do unknown or ambiguous keys).

### Threads

Separate DSP instances can render in parallel from Python threads. `compute()` releases the GIL, so 4 threads give about 3.5x the throughput of one.

```python
import threading
import numpy as np
from cyfaust import create_dsp_factory_from_string

factory = create_dsp_factory_from_string("osc", 'import("stdfaust.lib"); process = os.osc(440);')

def render(out):
    dsp = factory.create_dsp_instance()
    dsp.init(48000)
    dsp.compute(out.shape[1], np.zeros((0, out.shape[1]), np.float32), out)

outs = [np.zeros((1, 48000), np.float32) for _ in range(4)]
threads = [threading.Thread(target=render, args=(o,)) for o in outs]
for t in threads: t.start()
for t in threads: t.join()
```

Limits:

- Calls on one instance run one at a time.

- Compilation runs one at a time across the process, because libfaust keeps one global compiler state. A box or signal context holds it until the context exits, so other threads' compiles wait.

See the [Getting Started](https://shakfu.github.io/cyfaust/getting-started/) guide and [Examples](https://shakfu.github.io/cyfaust/examples/) for more usage patterns including the Box API, Signal API, buffer computation, and serialization.

## Command-Line Interface

cyfaust provides a CLI accessible via the `cyfaust` command or `python -m cyfaust`:

```bash
cyfaust <command> [options]
```

| Command | Description |
|---------|-------------|
| `version` | Show cyfaust and libfaust version information |
| `info` | Display DSP metadata, inputs, outputs, and dependencies |
| `compile` | Compile Faust DSP to target backend (cpp, c, rust, codebox) |
| `expand` | Expand Faust DSP to self-contained code with all imports resolved |
| `diagram` | Generate SVG block diagrams |
| `play` | Play a DSP file with RtAudio |
| `params` | List DSP parameters, or get/set control values by path/label |
| `validate` | Check a DSP file for errors |
| `bitcode` | Save/load compiled DSP as bitcode for faster loading |
| `json` | Export DSP metadata as JSON |

Examples:

```bash
cyfaust play osc.dsp -d 5                     # play for 5 seconds
cyfaust compile synth.dsp -b cpp -o synth.cpp  # compile to C++
cyfaust params synth.dsp                       # list parameters (path, kind, range, value)
cyfaust params synth.dsp --get gain            # read a control value
cyfaust params synth.dsp --set gain 0.5        # set a control value
cyfaust json instrument.dsp --pretty           # export metadata
cyfaust validate filter.dsp --strict           # check for errors
```

See the full [CLI Reference](https://shakfu.github.io/cyfaust/cli/) for all options.

## Building from Source

```bash
git clone https://github.com/shakfu/cyfaust.git
cd cyfaust
make        # build libfaust, then install cyfaust into .venv
make test   # build, then run tests
```

Common build targets:

```bash
make build             # interpreter build (default)
make build-llvm        # LLVM build (downloads prebuilt libfaust with LLVM)
make test              # build, then test
make test-llvm         # build LLVM, then test
make wheel             # build wheel (cyfaust)
make wheel-llvm        # build LLVM wheel (cyfaust-llvm)
make qa                # lint, typecheck (mypy, ty), format
```

All targets build the static variant, as published on PyPI. A dynamic build links `libfaust` as a shared library and splits the API into submodules. It is an experimental development option; see [Dynamic Build](docs/dev/dynamic-build.md).

`make wheel` takes build options (set via `make wheel VAR=1`):

| Option | Default | Description |
|--------|---------|-------------|
| `STATIC` | 1 | Build with static `libfaust`; `0` builds the experimental dynamic variant |
| `LLVM` | 0 | Build with LLVM backend (requires `STATIC=1`) |
| `INCLUDE_SNDFILE` | 1 | Include sndfile support |
| `ALSA` | 1 | ALSA audio (Linux) |
| `PULSE` | 0 | PulseAudio (Linux) |
| `JACK` | 0 | JACK (Linux/macOS) |
| `WASAPI` | 1 | WASAPI (Windows) |
| `ASIO` | 0 | ASIO (Windows) |
| `DSOUND` | 0 | DirectSound (Windows) |

### Windows

On Windows, use the provided build script:

```bash
python scripts/build_windows.py              # static wheel (default)
python scripts/build_windows.py --clean      # clean first, then build
python scripts/build_windows.py --test       # build + install + run tests
```

Prerequisites: Visual Studio 2022 (or MSVC Build Tools), Python 3.10+, [uv](https://docs.astral.sh/uv/), and CMake.

See the full [Building from Source](https://shakfu.github.io/cyfaust/building/) guide for platform prerequisites, LLVM backend details, and wheel building instructions.

## Platform Support

**Interpreter backend (cyfaust):**

| Platform | Architecture | Status |
|----------|-------------|--------|
| macOS | arm64 (Apple Silicon) | Wheel |
| Linux | x86_64 | Wheel (glibc 2.28+) |
| Windows | x86_64 | Wheel |

**LLVM backend (cyfaust-llvm):**

| Platform | Architecture | Status |
|----------|-------------|--------|
| macOS | arm64 (Apple Silicon) | Wheel |
| Linux | x86_64 | Wheel (glibc 2.34+) |
| Windows | x86_64 | Not supported (prebuilt `libfaustwithllvm.lib` has an incompatible MSVC ABI) |

## Prior Art of Faust + Python

- [DawDreamer](https://github.com/DBraun/DawDreamer) by David Braun: Digital Audio Workstation with Python; VST instruments/effects, parameter automation, FAUST, JAX, Warp Markers, and JUCE processors. Full-featured and well-maintained. Use this for actual work! (pybind11)

- [faust_python](https://github.com/marcecj/faust_python) by Marc Joliet: A Python FAUST wrapper implemented using the CFFI (updated 2015). There's a more recent (updated in 2019) [fork](https://github.com/hrtlacek/faust_python) by Patrik Lechner. (cffi)

- [pyfaust](https://github.com/amstan/pyfaust) by Alexandru Stan: Embed Faust DSP Programs in Python. (cffi)

- [faust-ctypes](https://gitlab.com/adud2/faust-ctypes): a port of Marc Joliet's FaustPy from CFFI to Ctypes. (ctypes)

- [faustpp](https://github.com/jpcima/faustpp): A post-processor for faust, which enables more flexible code generation.
