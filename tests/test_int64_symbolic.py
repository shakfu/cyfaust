"""sig_int64 / is_sig_int64 and boxes_to_signals2 (libfaust 2.83.1+)."""

import pytest

try:
    from cyfaust.box import (
        box_context,
        box_par,
        box_seq,
        box_wire,
        boxes_to_signals,
        boxes_to_signals2,
        dsp_to_boxes,
    )
    from cyfaust.signal import (
        Signal,
        SignalVector,
        create_source_from_signals,
        is_sig_int,
        is_sig_int64,
        sig_add,
        sig_input,
        sig_int,
        sig_int64,
        signal_context,
    )
except ImportError:
    from cyfaust import (  # static build
        Signal,
        SignalVector,
        box_context,
        box_par,
        box_seq,
        box_wire,
        boxes_to_signals,
        boxes_to_signals2,
        create_source_from_signals,
        dsp_to_boxes,
        is_sig_int,
        is_sig_int64,
        sig_add,
        sig_input,
        sig_int,
        sig_int64,
        signal_context,
    )

BIG = 2**40  # does not fit in a 32-bit int


def test_sig_int64_roundtrip():
    with signal_context():
        assert is_sig_int64(sig_int64(BIG)) == {"i": BIG}
        assert is_sig_int64(sig_int64(-(2**63))) == {"i": -(2**63)}


def test_int64_and_int_are_distinct():
    with signal_context():
        assert is_sig_int(sig_int64(BIG)) == {}
        assert is_sig_int64(sig_int(3)) == {}
        assert not sig_int(3).is_int64()


def test_sig_int64_oo():
    with signal_context():
        s = Signal.from_int64(BIG)
        assert s.is_int64()
        assert is_sig_int64(s) == {"i": BIG}


def test_sig_int64_out_of_range():
    with signal_context(), pytest.raises(OverflowError):
        sig_int64(2**63)


def test_sig_int64_compiles():
    with signal_context():
        sv = SignalVector()
        sv.add(sig_int64(BIG))
        src = create_source_from_signals("t", sv, "cpp")
        assert src is not None
        assert str(BIG) in src


@pytest.mark.xfail(
    reason="libfaust 2.95.5 normalizer asserts on int64 terms (mterm.cpp:542)", strict=False
)
def test_sig_int64_arithmetic_compiles():
    with signal_context():
        sv = SignalVector()
        sv.add(sig_add(sig_input(0), sig_int64(5)))
        assert create_source_from_signals("t", sv, "cpp") is not None


def test_boxes_to_signals2_skips_normal_form():
    with box_context():
        b = dsp_to_boxes("t", "process = _ <: _,_ :> _ : +(1) : *(2);")
        normal = [s.to_string() for s in boxes_to_signals(b)]
        symbolic = [s.to_string() for s in boxes_to_signals2(b)]
    assert len(symbolic) == 1
    assert "+(IN[0],IN[0])" in symbolic[0]  # kept as written
    assert "+(IN[0],IN[0])" not in normal[0]  # simplified to 2*IN[0]


def test_boxes_to_signals2_compiles():
    with box_context():
        b = dsp_to_boxes("t", "process = _ <: _,_ :> _ : +(1) : *(2);")
        assert create_source_from_signals("t", boxes_to_signals2(b), "cpp") is not None


def test_boxes_to_signals2_error_returns_none(capsys):
    with box_context():
        bad = box_seq(box_par(box_wire(), box_wire()), box_wire())
        assert boxes_to_signals2(bad) is None
    assert "sequential composition" in capsys.readouterr().out
