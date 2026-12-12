# API Reference

## Architecture

![cyfaust architecture](../assets/architecture.svg)

## Modules

cyfaust provides Python bindings for the Faust DSP language. Every name imports from `cyfaust`. The reference groups them by area:

| Area | Description |
|--------|-------------|
| [Interpreter](interp.md) | Faust interpreter backend, DSP factory/instance creation, RtAudio driver |
| [LLVM Backend](llvm.md) | LLVM JIT backend (`LlvmDspFactory`/`LlvmDsp`), native codegen, IR/machine-code serialization |
| [Box API](box.md) | Box API for functional signal composition |
| [Signal API](signal.md) | Signal API for lower-level DSP composition |
| [Common Utilities](common.md) | Shared utilities (ParamArray, resource paths) |
| [Sound File Players](player.md) | Sound file player classes |

## Design

The Box and Signal APIs offer **dual interfaces**:

- **Functional**: Standalone functions like `box_int()`, `sig_input()`, `box_seq()`
- **Object-oriented**: Class methods like `Box.from_int()`, `Signal.from_input()`

Both interfaces produce identical results. The functional API mirrors the C API naming while the OO API provides a more Pythonic interface.

## Context Managers

The Box and Signal APIs require a compilation context. Use the provided context managers:

```python
from cyfaust import box_context

with box_context():
    # box operations here
    ...
```

```python
from cyfaust import signal_context

with signal_context():
    # signal operations here
    ...
```
