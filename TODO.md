# TODO

## High

### cyfaust - Core API

- [ ] Port the `InterpreterDsp` lifetime and threading fixes to `LlvmDsp` (`src/static/cyfaust/backend_llvm.pxi`): instance owns its pointer and holds its factory, `_check_live()` guards, weakref registries under `_factory_lock` with the generation check, critical sections on instance methods, `startMTDSPFactories()` on free-threaded builds. Then drop the `if(LLVM)` exclusion of `CYTHON_FT_FLAGS` in `CMakeLists.txt`. Needs an `-DLLVM=ON` build to test.

- [ ] Ship free-threaded wheels: add `cp314t-*` to `[tool.cibuildwheel] build` and `3.14t` to the release matrices.

## Medium

### cyfaust - Core API

- [ ] Add additional Python debug/validation checks

- [ ] Report upstream: in libfaust 2.95.5, an int64 constant in arithmetic (`sig_add(sig_input(0), sig_int64(5))`) fails the normalizer assertion at `compiler/normalize/mterm.cpp:542`, so compiling returns an error. An int64 constant alone compiles. Reproducer: `tests/test_int64_symbolic.py::test_sig_int64_arithmetic_compiles` (non-strict xfail). Remove the xfail once a fixed Faust is pinned.

- [ ] Raise on failed factory creation instead of printing the error and returning `None` (`from_string`, `from_file`, `from_boxes`, `from_signals`, `from_bitcode*`, `from_sha_key`, and the LLVM `from_*`). A caller who skips the `None` check gets an `AttributeError` far from the cause. Raise `RuntimeError` with libfaust's message, or `FileNotFoundError` for a missing file. This breaks code that checks for `None`, so it needs a CHANGELOG note, `.pyi` updates, and changes to the tests that assert `is None`.

### cyfaust.box

- [ ] Add thin wrapper classes around `Box` for specific box types

### cyfaust.signal

- [ ] Add thin wrapper classes around `Signal` for specific signal types

- [ ] Improve docstrings throughout the signal module (~44% coverage vs box's ~98%)

## Low

### cyfaust.box

- [ ] Uncomment and expose `getUserData` wrapper (declared in .pxd, commented out in .pyx) in cyfaust.box

### cyfaust.signal

- [ ] Uncomment and expose `getUserData` wrapper (declared in .pxd, commented out in .pyx) in cyfaust.signal
