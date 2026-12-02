from tts_studio.script import parse_script, speakers_in, split_sentences

def test_parse():
    segs = parse_script("# 1장\n[A] 안녕하세요. 반갑습니다.\n\n(쉼 2)\nB: 네.")
    kinds = [s.kind for s in segs]
    assert kinds == ["chapter", "speech", "pause", "speech"]
    assert speakers_in(segs) == ["A", "B"] and segs[2].seconds == 2

def test_long_sentence_is_split():
    assert all(len(x) <= 50 for x in split_sentences("가나다, " * 40, 50))
