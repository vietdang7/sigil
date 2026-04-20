# tests/test_profile.py
from compressor import Profile


def test_profile_loads_general(tmp_path):
    f = tmp_path / "profiles.yml"
    f.write_text(
        """
profiles:
  general:
    description: "General"
    substitute_tier1_verbs: true
    substitute_tier2_nouns: true
    substitute_tier3_modals: true
    aggressive_article_drop: true
    aggressive_conjunction_drop: true
    preserve_capitalized_multiword: false
    warn_on_legal_indicators: true
    legal_density_threshold: 2
""",
        encoding="utf-8",
    )
    p = Profile.from_file(str(f), name="general")
    assert p.name == "general"
    assert p.aggressive_article_drop is True
    assert p.legal_density_threshold == 2


def test_profile_unknown_name_raises(tmp_path):
    f = tmp_path / "profiles.yml"
    f.write_text("profiles:\n  general:\n    description: G\n", encoding="utf-8")
    import pytest
    with pytest.raises(KeyError):
        Profile.from_file(str(f), name="legal")
