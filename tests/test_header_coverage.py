"""Every function the wrapped libfaust compiler headers export is declared in a .pxd.

Fails after a Faust version bump that adds a function cyfaust does not declare.
Parsing is regex-based: a name the parser picks up wrongly, or one left
unwrapped on purpose, goes in ALLOWED_MISSING.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INC = ROOT / "include" / "faust" / "dsp"
PXD = ROOT / "src" / "cyfaust"
STATIC_PXD = ROOT / "src" / "static" / "cyfaust"

# header -> .pxd files that may declare its functions
HEADERS = {
    "libfaust-box.h": [PXD / "faust_box.pxd", PXD / "faust_signal.pxd"],
    "libfaust-signal.h": [PXD / "faust_signal.pxd"],
    "libfaust.h": [PXD / "faust_interp.pxd"],
    "interpreter-dsp.h": [PXD / "faust_interp.pxd"],
    "llvm-dsp.h": [STATIC_PXD / "faust_llvm.pxd"],
}

# header -> names deliberately not declared
ALLOWED_MISSING: dict[str, set[str]] = {}

# Guards against a parser regression that finds nothing and passes vacuously.
MIN_FUNCTIONS = {
    "libfaust-box.h": 100,
    "libfaust-signal.h": 100,
    "libfaust.h": 5,
    "interpreter-dsp.h": 20,
    "llvm-dsp.h": 30,
}


def header_functions(path: Path) -> set[str]:
    src = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
    src = re.sub(r"//.*", "", src)
    names = set(re.findall(r"LIBFAUST_API\s+[\w:<>*&\s]+?[\s*&](\w+)\s*\(", src))
    # method declarations inside exported classes
    names |= set(
        re.findall(
            r"^\s*(?:virtual\s+)?[\w:<>*&]+[\s*&]+(\w+)\s*\([^;{]*\)\s*(?:const\s*)?(?:=\s*0)?;",
            src,
            re.M,
        )
    )
    return names


def missing(header: str) -> set[str]:
    pxd = "".join(p.read_text() for p in HEADERS[header])
    return {n for n in header_functions(INC / header) if not re.search(rf"\b{n}\b", pxd)}


@pytest.mark.parametrize("header", sorted(HEADERS))
def test_parser_finds_functions(header):
    assert len(header_functions(INC / header)) >= MIN_FUNCTIONS[header]


@pytest.mark.parametrize("header", sorted(HEADERS))
def test_header_functions_declared(header):
    undeclared = missing(header) - ALLOWED_MISSING.get(header, set())
    assert not undeclared, f"{header} functions missing from .pxd: {sorted(undeclared)}"


@pytest.mark.parametrize("header", sorted(ALLOWED_MISSING))
def test_allowlist_not_stale(header):
    stale = ALLOWED_MISSING[header] - missing(header)
    assert not stale, f"declared now, remove from ALLOWED_MISSING: {sorted(stale)}"
