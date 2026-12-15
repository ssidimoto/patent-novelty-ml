"""IPC parsing (src/classic/codes.py). Toy vocabulary only, no data/ access."""
from src.classic.codes import MainGroupParser, split_codes

VOCAB = {
    "A61B100", "A61B1700", "A61B500", "A61B502", "A61B507",      # A61B 1/00, 17/00, 5/00, 5/02, 5/07
    "G06F100", "G06F120", "G06F1200",                           # G06F 1/00, 1/20, 12/00
    "C08F200", "C08F220", "C08F22000",                          # C08F 2/00, 2/20, 220/00
    "H04L100", "H04L122", "H04L1200",                           # H04L 1/00, 1/22, 12/00
    "A61N100", "A61N136",                                       # A61N 1/00, 1/36
    "C07D21300",                                                # C07D 213/00
}


def test_split_codes():
    assert split_codes("A61B507, G06Q3002") == ["A61B507", "G06Q3002"]
    assert split_codes(" a61b507,A61B507 ,") == ["A61B507"]
    assert split_codes(None) == [] and split_codes(float("nan")) == []
    assert split_codes(["H04W6400", "H04W6400"]) == ["H04W6400"]


def test_three_digit_codes_are_unambiguous():
    p = MainGroupParser(VOCAB)
    assert p.parse("A61B507") == ("A61B 5", "07", "unique")
    assert p.main_group("A61B500") == "A61B 5"


def test_head_rule_unique():
    p = MainGroupParser(VOCAB)
    # 5/0245 (head A61B500 seen) vs 50/245 (head A61B5000 unseen) vs 502/45 (unseen)
    assert p.parse("A61B50245") == ("A61B 5", "0245", "unique")
    assert p.main_group("C07D21378") == "C07D 213"          # 213/78: only C07D21300 is a seen head


def test_parent_rule():
    p = MainGroupParser(VOCAB)
    # 1/734 needs parent 1/73 = 'A61B173' (unseen) -> 17/34
    assert p.parse("A61B1734") == ("A61B 17", "34", "parent")
    # 1/365: head 1/00 seen, head 13/00 unseen -> unique
    assert p.main_group("A61N1365") == "A61N 1"


def test_decimal_rule():
    p = MainGroupParser(VOCAB)
    # 1/200 is not a valid subgroup (equals 1/20): G06F1200 is 12/00 although 1/00 and 1/20 are seen
    assert p.parse("G06F1200") == ("G06F 12", "00", "unique")
    # 2/2010 and 22/010 end in 0 -> 220/10
    assert p.main_group("C08F22010") == "C08F 220"


def test_tie_takes_shortest_subgroup():
    p = MainGroupParser(VOCAB)
    # 1/226 (head 1/00 and parent 1/22 seen) vs 12/26 (head 12/00 seen, 2-digit subgroup) -> 12/26
    assert p.parse("H04L1226") == ("H04L 12", "26", "tie")


def test_fallback_and_malformed():
    p = MainGroupParser(VOCAB)
    assert p.parse("B99Z1234") == ("B99Z 12", "34", "fallback")      # no head seen: 2-digit subgroup
    assert p.parse("B99Z10200") == ("B99Z 102", "00", "fallback")
    assert p.parse("H02P25") == ("H02P25", "", "malformed")
    assert p.main_groups(["A61B507", "A61B50245", "A61B1734"]) == ["A61B 5", "A61B 17"]


def test_parse_is_vocabulary_driven():
    # with 50/00 seen, the parent rule still picks 5/0245 (parent 5/02 seen, 50/24 unseen) ...
    assert MainGroupParser(VOCAB | {"A61B5000"}).parse("A61B50245") == ("A61B 5", "0245", "parent")
    # ... and if 'A61B5024' is seen too (5/024 or 50/24: the string cannot tell), the tie takes 50/245
    assert MainGroupParser(VOCAB | {"A61B5000", "A61B5024"}).parse("A61B50245") == ("A61B 50", "245", "tie")
