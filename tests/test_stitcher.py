# tests/test_stitcher.py
from compressor import Segment, stitch, apply_sentence_sigils


def test_stitch_round_trip_no_transform():
    segs = [
        Segment("prose", "hello "),
        Segment("inline_code", "`foo()`"),
        Segment("prose", " world"),
    ]
    assert stitch(segs) == "hello `foo()` world"


def test_apply_sigil_command_exclaim_for_imperative():
    out = apply_sentence_sigils("please run the test")
    assert out.startswith("!")


def test_apply_sigil_question_for_interrogative():
    out = apply_sentence_sigils("why does this fail?")
    assert out.startswith("?")


def test_apply_sigil_hedge_for_modal():
    out = apply_sentence_sigils("this might be wrong")
    assert out.startswith("~")


def test_apply_sigil_declarative_no_prefix():
    out = apply_sentence_sigils("the sky is blue.")
    # No sigil added for plain declarative.
    assert not out.startswith(("!", "?", "~", "⚠"))
