# Makefile frontend for cyfaust scikit-build-core project
#
# This Makefile wraps common build commands for convenience.
# The actual build is handled by scikit-build-core via pyproject.toml and CMakeLists.txt

# Build options (set to 1 to enable)
STATIC := 1
LLVM := 0
INCLUDE_SNDFILE := 1

# Audio backend options (Linux)
ALSA := 1
PULSE := 0
JACK := 0

# Audio backend options (Windows)
ASIO := 0
WASAPI := 1
DSOUND := 0

# Python command (for manage.py) - use 'python' on Windows, 'python3' elsewhere
ifeq ($(OS),Windows_NT)
    PYTHON := python
else
    PYTHON := python3
endif

# Static library paths (Windows uses .lib, Unix uses .a)
ifeq ($(OS),Windows_NT)
    LIBFAUST := ./lib/static/libfaust.lib
    LIBFAUSTWITHLLVM := ./lib/static/libfaustwithllvm.lib
    LIBSAMPLERATE := ./lib/static/samplerate.lib
    LIBSNDFILE := ./lib/static/sndfile.lib
else
    LIBFAUST := ./lib/static/libfaust.a
    LIBFAUSTWITHLLVM := ./lib/static/libfaustwithllvm.a
    LIBSAMPLERATE := ./lib/static/libsamplerate.a
    LIBSNDFILE := ./lib/static/libsndfile.a
endif

# Build CMAKE_ARGS from options
CMAKE_OPTS := -DSTATIC=$(if $(filter 1,$(STATIC)),ON,OFF)
CMAKE_OPTS += -DLLVM=$(if $(filter 1,$(LLVM)),ON,OFF)
CMAKE_OPTS += -DINCLUDE_SNDFILE=$(if $(filter 1,$(INCLUDE_SNDFILE)),ON,OFF)
CMAKE_OPTS += -DALSA=$(if $(filter 1,$(ALSA)),ON,OFF)
CMAKE_OPTS += -DPULSE=$(if $(filter 1,$(PULSE)),ON,OFF)
CMAKE_OPTS += -DJACK=$(if $(filter 1,$(JACK)),ON,OFF)
CMAKE_OPTS += -DASIO=$(if $(filter 1,$(ASIO)),ON,OFF)
CMAKE_OPTS += -DWASAPI=$(if $(filter 1,$(WASAPI)),ON,OFF)
CMAKE_OPTS += -DDSOUND=$(if $(filter 1,$(DSOUND)),ON,OFF)

export CMAKE_ARGS := $(CMAKE_OPTS)

# When INCLUDE_SNDFILE=1, the CMake link step pulls in sndfile.lib and
# samplerate.lib (see CMakeLists.txt), so the build targets must provision them.
SNDFILE_DEPS := $(if $(filter 1,$(INCLUDE_SNDFILE)),$(LIBSAMPLERATE) $(LIBSNDFILE),)

.PHONY: all sync faust faustwithllvm samplerate sndfile build rebuild test wheel sdist \
        generate-static release verify-sync verify-generated pytest clean distclean reset help \
        wheel-static wheel-dynamic wheel-windows wheel-llvm wheel-repair wheel-check \
        publish publish-test build-llvm test-llvm build-static test-static \
        build-dynamic test-dynamic test-ft \
        docs docs-serve docs-deploy docs-diagram docs-clean \
        typecheck lint format qa

# Default target
all: build

# ----------------------------------------------------------------------------
# Dependency management (via manage.py)
# ----------------------------------------------------------------------------
$(LIBFAUST):
	$(PYTHON) scripts/manage.py setup --faust

$(LIBSAMPLERATE):
	$(PYTHON) scripts/manage.py setup --samplerate

$(LIBSNDFILE):
	$(PYTHON) scripts/manage.py setup --sndfile

faust: $(LIBFAUST)
	@echo "libfaust DONE"

$(LIBFAUSTWITHLLVM):
	$(PYTHON) scripts/manage.py setup --faustwithllvm

faustwithllvm: $(LIBFAUSTWITHLLVM)
	@echo "libfaustwithllvm DONE"

samplerate: $(LIBSAMPLERATE)
	@echo "libsamplerate DONE"

sndfile: $(LIBSAMPLERATE) $(LIBSNDFILE)
	@echo "libsndfile DONE"

# ----------------------------------------------------------------------------
# Build commands (via uv + scikit-build-core)
# ----------------------------------------------------------------------------

# Sync environment (initial setup). Static, the variant published as wheels.
sync: faust generate-static $(SNDFILE_DEPS)
	CMAKE_ARGS="-DSTATIC=ON" uv sync

# Build/rebuild the extension after code changes (static)
build: faust generate-static $(SNDFILE_DEPS)
	CMAKE_ARGS="-DSTATIC=ON" uv sync --reinstall-package cyfaust

# Alias for build
rebuild: build

# Run tests
test: build verify-sync verify-generated
	uv run pytest tests/ -v
	@rm -f DumpCode-*.txt DumpMem-*.txt

# Experimental dynamic build (shared libfaust, split submodules).
# See docs/dev/dynamic-build.md.
build-dynamic: faust $(SNDFILE_DEPS)
	CMAKE_ARGS="-DSTATIC=OFF" uv sync --reinstall-package cyfaust

test-dynamic: build-dynamic verify-sync verify-generated
	uv run --no-sync pytest tests/ -v
	@rm -f DumpCode-*.txt DumpMem-*.txt

# Build wheel (uses Makefile's STATIC setting, default static)
wheel: faust generate-static
	uv build --wheel

# Build source distribution
sdist: faust
	uv build --sdist

# Generate static source from dynamic modules
generate-static:
	$(PYTHON) scripts/generate_static.py

# Build static wheel (statically linked, no external dylib needed)
wheel-static: faust generate-static
	CMAKE_ARGS="-DSTATIC=ON" uv build --wheel

# Build dynamic wheel (links to libfaust dylib, then bundles via delocate/auditwheel)
wheel-dynamic: faust
	CMAKE_ARGS="-DSTATIC=OFF" uv build --wheel
	$(MAKE) wheel-repair

# Build LLVM static wheel (LLVM JIT backend, ~71MB binary)
# Renames to cyfaust-llvm for PyPI distribution
wheel-llvm: faustwithllvm generate-static
	CMAKE_ARGS="-DSTATIC=ON -DLLVM=ON" uv build --wheel
	$(PYTHON) scripts/rename_wheel.py dist/cyfaust-*.whl cyfaust-llvm --delete

# Build with LLVM backend (for development)
build-llvm: faustwithllvm generate-static
	CMAKE_ARGS="-DSTATIC=ON -DLLVM=ON" uv sync --reinstall-package cyfaust

# Test LLVM build
test-llvm: build-llvm
	uv run pytest tests/ -v
	@rm -f DumpCode-*.txt DumpMem-*.txt

# Aliases kept for existing scripts: build and test are static now
build-static: build
test-static: test

# Build and test on free-threaded CPython, in its own env so .venv keeps the
# GIL build. -W error::RuntimeWarning fails if a module turns the GIL back on.
FT_PYTHON ?= 3.15t
FT_VENV ?= .venv-ft

test-ft: faust $(SNDFILE_DEPS)
	UV_PROJECT_ENVIRONMENT=$(FT_VENV) CMAKE_ARGS="-DSTATIC=OFF" uv sync --python $(FT_PYTHON) --reinstall-package cyfaust
	UV_PROJECT_ENVIRONMENT=$(FT_VENV) uv run --no-sync pytest tests/ -v -W error::RuntimeWarning
	@rm -f DumpCode-*.txt DumpMem-*.txt

# Repair wheel by bundling dynamic libraries (platform-specific)
wheel-repair:
ifeq ($(shell uname),Darwin)
	@echo "Running delocate to bundle libfaust.dylib..."
	DYLD_LIBRARY_PATH=lib uv run delocate-wheel -v dist/*.whl
else ifeq ($(shell uname),Linux)
	@echo "Running auditwheel to bundle libfaust.so..."
	LD_LIBRARY_PATH=lib uv run auditwheel repair dist/*.whl -w dist/
else
	@echo "Running delvewheel to bundle faust.dll..."
	uv run delvewheel repair --add-path lib dist/*.whl -w dist/
endif

# Build Windows wheel in one shot (builds all dependencies, wheel, and bundles DLL)
# Usage: make wheel-windows
wheel-windows: faust samplerate sndfile
	@echo "Building Windows wheel with bundled faust.dll..."
	CMAKE_ARGS="-DSTATIC=OFF" uv build --wheel
	uv run delvewheel repair --add-path lib dist/*.whl -w dist/
	@echo "Windows wheel built successfully in dist/"

# Build release wheels (static, for PyPI distribution)
release: faust generate-static
	CMAKE_ARGS="-DSTATIC=ON" uv build --wheel --python 3.10
	CMAKE_ARGS="-DSTATIC=ON" uv build --wheel --python 3.11
	CMAKE_ARGS="-DSTATIC=ON" uv build --wheel --python 3.12
	CMAKE_ARGS="-DSTATIC=ON" uv build --wheel --python 3.13
	CMAKE_ARGS="-DSTATIC=ON" uv build --wheel --python 3.14
	uv run twine check dist/*

# ----------------------------------------------------------------------------
# Publishing (via twine)
# ----------------------------------------------------------------------------

# Check wheel/sdist with twine
wheel-check:
	uv run twine check dist/*

# Publish to TestPyPI
publish-test: wheel-check
	uv run twine upload --repository testpypi dist/*

# Publish to PyPI
publish: wheel-check
	uv run twine upload dist/*

# Verify static/dynamic build sync
verify-sync:
	@$(PYTHON) scripts/verify_build_sync.py

# Verify the generated static source is not stale. Regenerates from the dynamic
# modules and fails if src/static/cyfaust/cyfaust.pyx differs, i.e. someone
# hand-edited it or forgot to run 'make generate-static'. Compares against the
# working-tree file (not git) so a correct-but-uncommitted regeneration passes;
# non-mutating: the original is restored on mismatch. Pairs with verify-sync,
# which guards the .pxd files the generator also rewrites.
verify-generated:
	@cp src/static/cyfaust/cyfaust.pyx src/static/cyfaust/cyfaust.pyx.orig
	@$(PYTHON) scripts/generate_static.py >/dev/null
	@if diff -q src/static/cyfaust/cyfaust.pyx.orig src/static/cyfaust/cyfaust.pyx >/dev/null; then \
		rm -f src/static/cyfaust/cyfaust.pyx.orig; \
		echo "OK: generated static source is up to date"; \
	else \
		diff -u src/static/cyfaust/cyfaust.pyx.orig src/static/cyfaust/cyfaust.pyx | head -40; \
		mv -f src/static/cyfaust/cyfaust.pyx.orig src/static/cyfaust/cyfaust.pyx; \
		echo "ERROR: src/static/cyfaust/cyfaust.pyx is stale."; \
		echo "Edit only src/cyfaust/*.pyx, then run 'make generate-static' and commit."; \
		exit 1; \
	fi

# Run pytest directly
pytest: faust $(SNDFILE_DEPS)
	uv run pytest tests/ -vv
	@rm -f DumpCode-*.txt DumpMem-*.txt

# ----------------------------------------------------------------------------
# Documentation (via mkdocs)
# ----------------------------------------------------------------------------

# Build documentation site
docs:
	uv run mkdocs build

# Serve documentation locally with live reload
docs-serve:
	uv run mkdocs serve

# Deploy documentation to GitHub Pages
docs-deploy:
	uv run mkdocs gh-deploy --force

# Regenerate architecture diagram (requires d2: https://d2lang.com)
docs-diagram:
	d2 docs/assets/architecture.d2 docs/assets/architecture.svg

# Clean built documentation
docs-clean:
	@rm -rf site/

# ----------------------------------------------------------------------------
# QA
# ----------------------------------------------------------------------------

typecheck:
	uv run mypy src/ && uvx ty check src/

lint:
	@uv run ruff check --fix src/ tests/

format:
	@uv run ruff format src/ tests/

qa: lint typecheck format


# ----------------------------------------------------------------------------
# Cleanup
# ----------------------------------------------------------------------------

# Clean build artifacts
clean:
	@$(PYTHON) scripts/manage.py clean
	@rm -rf build/ dist/ *.egg-info/ src/*.egg-info/
	@rm -rf .pytest_cache/ CMakeCache.txt CMakeFiles/
	@rm -rf site/
	@rm -f DumpCode-*.txt DumpMem-*.txt
	@find . -name "*.so" -delete 2>/dev/null || true
	@find . -name "*.pyd" -delete 2>/dev/null || true
	@find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

# Clean everything including CMake cache
distclean: clean

# Full reset (remove dependencies too)
reset:
	@$(PYTHON) scripts/manage.py clean --reset

# ----------------------------------------------------------------------------
# Help
# ----------------------------------------------------------------------------
help:
	@echo "cyfaust build system (scikit-build-core + uv)"
	@echo ""
	@echo "Dependency targets:"
	@echo "  faust         - Download libfaust (interpreter backend)"
	@echo "  faustwithllvm - Download libfaustwithllvm (LLVM JIT backend)"
	@echo "  samplerate    - Build libsamplerate"
	@echo "  sndfile       - Build libsndfile"
	@echo ""
	@echo "Build targets:"
	@echo "  all          - Build/rebuild the extension (default)"
	@echo "  sync         - Sync environment (initial setup, static)"
	@echo "  build        - Rebuild extension after code changes (static)"
	@echo "  build-dynamic- Experimental dynamic build (docs/dev/dynamic-build.md)"
	@echo "  rebuild      - Alias for build"
	@echo "  build-llvm   - Build with LLVM backend (static, ~71MB)"
	@echo "  wheel        - Build wheel (uses STATIC setting)"
	@echo "  wheel-static - Build static wheel (libfaust embedded)"
	@echo "  wheel-dynamic- Build dynamic wheel (libfaust bundled via delocate)"
	@echo "  wheel-windows- Build Windows wheel (one-shot: deps + wheel + delvewheel)"
	@echo "  wheel-llvm   - Build LLVM wheel (libfaustwithllvm embedded)"
	@echo "  wheel-repair - Bundle dynamic libs into wheel (delocate/auditwheel)"
	@echo "  sdist        - Build source distribution"
	@echo "  release      - Build static wheels for all Python versions"
	@echo ""
	@echo "Test targets:"
	@echo "  test        - Run tests (static interpreter build)"
	@echo "  test-dynamic- Run tests (experimental dynamic build)"
	@echo "  test-llvm   - Run tests (LLVM build)"
	@echo "  test-ft     - Run tests on free-threaded Python (FT_PYTHON=3.15t, env .venv-ft)"
	@echo "  pytest      - Run pytest directly"
	@echo ""
	@echo "Publishing targets:"
	@echo "  wheel-check - Check wheel/sdist with twine"
	@echo "  publish-test - Publish to TestPyPI"
	@echo "  publish     - Publish to PyPI"
	@echo ""
	@echo "Documentation targets:"
	@echo "  docs        - Build documentation site"
	@echo "  docs-serve  - Serve docs locally with live reload"
	@echo "  docs-deploy - Deploy docs to GitHub Pages"
	@echo "  docs-diagram- Regenerate architecture diagram (requires d2)"
	@echo "  docs-clean  - Remove built documentation"
	@echo ""
	@echo "Cleanup targets:"
	@echo "  clean       - Remove build artifacts"
	@echo "  distclean   - Remove all generated files"
	@echo "  reset       - Full reset including dependencies"
	@echo ""
	@echo "Build options (set via make VAR=1):"
	@echo "  STATIC=0          - Build with dynamic libfaust (experimental)"
	@echo "  LLVM=1            - Build with LLVM backend (requires STATIC=1)"
	@echo "  INCLUDE_SNDFILE=1 - Include sndfile support (default)"
	@echo "  ALSA=1            - Enable ALSA (Linux, default)"
	@echo "  PULSE=1           - Enable PulseAudio (Linux)"
	@echo "  JACK=1            - Enable JACK (Linux/macOS)"
	@echo "  WASAPI=1          - Enable WASAPI (Windows, default)"
	@echo "  ASIO=1            - Enable ASIO (Windows)"
	@echo "  DSOUND=1          - Enable DirectSound (Windows)"
	@echo ""
	@echo "Example:"
	@echo "  make build              # Dynamic interpreter build (default)"
	@echo "  make STATIC=1 build     # Static interpreter build"
	@echo "  make build-llvm         # Static LLVM build"
	@echo "  make JACK=1 build       # Enable JACK support"
