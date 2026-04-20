# tests/test_detector.py
from compressor import detect_legal_density


def test_detector_low_density_returns_zero():
    text = "please analyze the function and fix the error"
    assert detect_legal_density(text) == 0


def test_detector_above_threshold_legal_english():
    text = (
        "The party shall hereby agree that pursuant to Section 4, "
        "notwithstanding any prior agreement, whereas the parties herein "
        "shall not exceed thereof the aforementioned amount."
    )
    assert detect_legal_density(text) >= 3  # ≥ 3 per ~30 words = >> 2/100


def test_detector_above_threshold_vietnamese():
    text = (
        "Căn cứ Luật số 61/2020/QH14, theo quy định tại Điều 15 Khoản 2 "
        "Điểm a Nghị định 31/2021, Điều 16 Khoản 3 quy định tại khoản này."
    )
    assert detect_legal_density(text) >= 3


def test_detector_respects_threshold_density_not_count():
    # 2 indicators in 1000 words is below threshold of 2 per 100.
    words = ["word"] * 1000
    words[10] = "shall"
    words[500] = "hereby"
    text = " ".join(words)
    from compressor import Profile
    p = Profile(name="t", legal_density_threshold=2)
    assert detect_legal_density(text) < p.legal_density_threshold
