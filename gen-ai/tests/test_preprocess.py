import pytest

from src.preprocess import TextPreprocessor

CONFIG = {
    "phrase_dict": {},
    "slang_dict": {"bgt": "banget", "abal": "palsu"},
    "stem_dict": {"makanannya": "makan"},
    "stopwords": ["yang", "dan", "nya"],
    "negation_words": ["tidak", "kurang"],
    "protected_words": ["banget", "tapi"],
    "valid_aspects": ["rasa", "harga"],
    "min_word_len": 4,
    "use_sastrawi": False,
}


@pytest.fixture
def pp():
    return TextPreprocessor(CONFIG)


def test_negation_merge(pp):
    assert pp.clean_text("tidak enak") == "tidak_enak"


def test_negation_survives_emoji(pp):
    assert pp.clean_text("tidak \U0001f60d enak") == "tidak_enak"


def test_slang(pp):
    assert "palsu" in pp.clean_text("bakso abal").split()


def test_price_removed(pp):
    assert "rb" not in pp.clean_text("Rp 25rb enak").split()


def test_stem_negated_token(pp):
    assert pp._stem_token("tidak_makanannya") == "tidak_makan"


def test_non_string(pp):
    assert pp.clean_text(None) == ""
