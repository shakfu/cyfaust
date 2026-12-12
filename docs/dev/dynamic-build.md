# Dynamic Build (Experimental)

All published wheels are static. The dynamic build is a development option. It is not released or supported.

## Layout

The dynamic build links `libfaust` as a shared library (`libfaust.dylib`, `libfaust.so`, `faust.dll`). It splits the API into 5 extension modules:

| Module | Contents |
|--------|----------|
| `cyfaust.interp` | Interpreter factories and instances, `RtAudioDriver` |
| `cyfaust.box` | Box API |
| `cyfaust.signal` | Signal API |
| `cyfaust.player` | Sound file players |
| `cyfaust.common` | Resource paths, `ParamArray`, libfaust locks |

`cyfaust/__init__.py` exports only `get_version`. Code written for the static wheel (`from cyfaust import ...`) must import from the submodules instead:

```python
from cyfaust.interp import create_dsp_factory_from_string
```

The static sources in `src/static/cyfaust/` are generated from the dynamic `.pyx` files by `scripts/generate_static.py`. Edit the dynamic sources, then run `make generate-static`.

## Targets

```bash
make build-dynamic     # dynamic build into .venv
make test-dynamic      # dynamic build, then test
make wheel STATIC=0    # dynamic wheel, libfaust not bundled
make wheel-dynamic     # dynamic wheel, libfaust bundled by delocate/auditwheel/delvewheel
make wheel-windows     # Windows: deps + dynamic wheel + delvewheel
python scripts/build_windows.py --dynamic    # Windows: dynamic wheel with bundled faust.dll
```

`make build`, `make test` and the other targets build static. CI tests both variants in `cyfaust-test-all.yml`; `cyfaust-test.yml` builds dynamic when its `variant` input is `dynamic`.

## `uv run` rebuilds as static

`pyproject.toml` sets `STATIC = "ON"` as the scikit-build-core default. `make build-dynamic` overrides it with `CMAKE_ARGS="-DSTATIC=OFF"`. A plain `uv run` re-syncs the project when its metadata changes, for example after editing `pyproject.toml`. That rebuild uses the default and replaces the dynamic build in `.venv` with a static one. Symptom: `import cyfaust.interp` fails.

Fix: run `make build-dynamic` again. To avoid it, use `uv run --no-sync`.

## Free-threaded CPython

Free-threaded builds are not supported in this release. The code supports them, and the test target runs on the dynamic build:

```bash
make test-ft                    # 3.15t, in .venv-ft
make test-ft FT_PYTHON=3.14t
```

`.venv-ft` is kept separate so `.venv` keeps the GIL build. Pytest runs with `-W error::RuntimeWarning`, so the run fails if a module re-enables the GIL.

Limits:

- Requires Cython 3.1+ (`freethreading_compatible`).
- The LLVM build does not declare free-threading support. `CMakeLists.txt` omits `CYTHON_FT_FLAGS` for `-DLLVM=ON` until `LlvmDsp` gets the `InterpreterDsp` lifetime fixes (see `TODO.md`).
- No CI job builds or tests free-threaded wheels.
