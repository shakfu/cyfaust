# TODO

## High

### cyfaust - Core API

- [ ] Port the `InterpreterDsp` lifetime fixes to `LlvmDsp` (`src/static/cyfaust/backend_llvm.pxi`): instance owns its pointer and holds its factory, `_check_live()` guard, `delete_all` frees instances first. Needs an `-DLLVM=ON` build to test.

## Medium

### cyfaust - Core API

- [ ] Add additional Python debug/validation checks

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
