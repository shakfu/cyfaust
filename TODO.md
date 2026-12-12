# TODO

## High

### cyfaust - Core API

- [ ] Port the `InterpreterDsp` lifetime fixes to `LlvmDsp` (`src/static/cyfaust/backend_llvm.pxi`): instance owns its pointer and holds its factory, `_check_live()` guard, `delete_all` frees instances first. Needs an `-DLLVM=ON` build to test.

## Medium

### cyfaust - Core API

- [ ] Add additional Python debug/validation checks

- [ ] Support free-threaded CPython (3.14t, 3.15t) via conditional compilation. When CMake sees `Py_GIL_DISABLED`, build with the Cython directive `freethreading_compatible=True` and compile in locks guarded by `#ifdef Py_GIL_DISABLED`. Before declaring support:
  - lock the factory's live-instance set in `interp.pyx`;
  - call `startMTDSPFactories()` at import, since libfaust's factory lock is opt-in (`compiler/lock_api.hh`);
  - serialize the box/signal APIs, which share one unlocked global context (`createLibContext`);
  - add a CI job on a `t` build and a test that compiles factories from several threads.
  Until then, `.python-version` pins `3.15+gil`; on a `t` build the modules turn the GIL back on at import.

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
