# tests/test_reducer.py
from compressor import reduce_grammar, Profile


def _prof(**over):
    p = Profile(name="test")
    for k, v in over.items():
        setattr(p, k, v)
    return p


def test_drop_articles():
    p = _prof(aggressive_article_drop=True, aggressive_conjunction_drop=False)
    assert reduce_grammar("I see a cat and the dog", p) == "I see cat and dog"


def test_keep_articles_when_disabled():
    p = _prof(aggressive_article_drop=False, aggressive_conjunction_drop=False)
    assert reduce_grammar("I see a cat", p) == "I see a cat"


def test_drop_that_conjunction():
    p = _prof(aggressive_article_drop=False, aggressive_conjunction_drop=True)
    assert reduce_grammar("I think that it works", p) == "I think it works"


def test_preserves_word_boundaries():
    p = _prof(aggressive_article_drop=True, aggressive_conjunction_drop=False)
    # "thesaurus" contains "the" but should not be touched
    assert reduce_grammar("read a thesaurus", p) == "read thesaurus"


def test_empty_input():
    p = _prof()
    assert reduce_grammar("", p) == ""
