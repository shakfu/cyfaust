# Faust master-dev (2.90.10) compatibility check

Date: 2026-10-19. Faust `master-dev` at `c9e2f6d` reports 2.90.10. It is not
released. cyfaust stays on 2.88.0 until a release ships.

## Results

| Build | Command | Result |
|-|-|-|
| Interpreter, dynamic | `make test` | 493 passed, 10 skipped |
| LLVM, static | `make test-llvm` | 493 passed, 9 failed, 1 skipped |

- The interpreter skips match 2.88.0: 9 need LLVM, 1 is the `box_fmod` abort.
- 8 LLVM failures are C, Rust and Codebox source generation. The local LLVM
  build left out those backends. 2.88.0 built the same way fails the same 8.
- 1 LLVM failure, `test_interp_read_dsp_factory_from_bitcode_file`, came from
  parallel runs sharing `/tmp/FaustDSP.fbc`. It passes alone.

## Upstream changes that affect cyfaust

- 96 files in `include/faust/` change: +946/-348 lines, beyond version strings.
- `resources/libraries/` adds `pinktrombone.lib`.
- `os.m_oscsin` now uses a fixed-point integer phase. The same DSP compiles to
  different code than in 2.88.0, so absolute benchmark numbers do not compare.
- `fix_sigs_api_export` in `scripts/manage.py` logged nothing on this tree.
  The signal tests pass. Before bumping, check whether the patch is still
  needed.

## faust#1344: `opt_level` ignored by the LLVM JIT

[grame-cncm/faust#1344](https://github.com/grame-cncm/faust/issues/1344).
Fixed on `master-dev`:

- `setOptlevel` now runs before `initJIT`.
- The factory cache key includes the target and the opt level.
- Opt levels below -1 are rejected.

Measured with the issue's chorus DSP through `LlvmDspFactory.from_string`.
Both versions use system LLVM 18.1.3 on x86-64 Linux. Load is the share of
real time; best of 3 runs at 128-frame blocks.

| libfaust | O0 | O1 | O3 | -1 |
|-|-|-|-|-|
| 2.88.0 | 0.063% | 0.063% | 0.063% | 0.063% |
| master-dev | 0.115% | 0.085% | 0.083% | 0.083% |

`createDSPFactoryFromSignals` was checked in source only.

## When upstream releases

1. Set `FAUST_VERSION` in `scripts/manage.py` and run `make test`.
2. Run `make test-llvm` against the release `libfaustwithllvm.a`.
3. Rerun the `opt_level` benchmark and confirm that O0 is slower than -1.
4. Consider moving `TEMP_PATH` in `tests/test_cyfaust_interp.py` to pytest's
   `tmp_path`.

## Building libfaustwithllvm from source (Ubuntu, system LLVM 18)

- `llvm-config-18 --libnames` lists `libPolly.a`, which Ubuntu does not
  install. Merge the archives with `Make.llvm.static INPUT=...`, passing only
  the archives present.
- Set `INCLUDE_LLVM_STATIC_IN_ARCHIVE=OFF` so CMake skips its own merge step.
- System LLVM also needs `-lzstd -lxml2` at link time. cyfaust's
  `CMakeLists.txt` passes only `-lz -ltinfo`. Supply the extra libraries with
  `LDFLAGS="-Wl,--no-as-needed -lzstd -lxml2"`.
