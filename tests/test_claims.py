"""Claims parser for HUPD publication claims (one string with all claims)."""
import pytest

from src.data.claims import parse_claims, claim_stats


def test_simple_three_claims():
    s = "1. A device comprising: a body; and a lid. 2. The device of claim 1, wherein the lid is red. 3. A method of using a device."
    cl = parse_claims(s)
    assert [c.num for c in cl] == [1, 2, 3]
    assert cl[0].text == "A device comprising: a body; and a lid."
    assert [c.dependent for c in cl] == [False, True, False]
    st = claim_stats(s)
    assert st["n_claims"] == 3 and st["n_indep_claims"] == 2
    assert st["claim1_text"] == "A device comprising: a body; and a lid."
    assert st["claim1_words"] == 8
    assert st["claim1_cancelled_in_pub"] is False and st["claims_parse_ok"] is True


def test_cancelled_range_at_start():
    s = "1-15. (canceled) 16. A dispenser comprising a container. 17. The dispenser of claim 16, wherein it is blue."
    cl = parse_claims(s)
    assert [c.num for c in cl] == list(range(1, 18))
    assert all(c.cancelled for c in cl[:15]) and not cl[15].cancelled
    st = claim_stats(s)
    assert st["claim1_cancelled_in_pub"] is True
    assert st["claim1_text"] is None and st["claim1_words"] is None
    assert st["n_claims"] == 2 and st["n_indep_claims"] == 1
    assert st["first_live_claim"] == 16


@pytest.mark.parametrize("word", ["(canceled)", "(cancelled)", "(Canceled)", "(CANCELLED)"])
def test_single_cancelled_spellings(word):
    s = f"1. {word} 2. {word} 3. A widget."
    st = claim_stats(s)
    assert st["claim1_cancelled_in_pub"] is True and st["n_claims"] == 1


def test_range_with_to():
    s = "1 to 3. (canceled) 4. A widget."
    assert [c.num for c in parse_claims(s)] == [1, 2, 3, 4]


def test_decimal_number_is_not_a_claim_boundary():
    s = "1. A tube having a ratio of 2. 5 to 1. 2. The tube of claim 1."
    cl = parse_claims(s)
    assert len(cl) == 2
    assert cl[0].text == "A tube having a ratio of 2. 5 to 1."


def test_claim_reference_followed_by_period():
    s = "1. A device. 2. The device as claimed in claim 1. 3. A method."
    cl = parse_claims(s)
    assert [c.num for c in cl] == [1, 2, 3]
    assert cl[1].text == "The device as claimed in claim 1." and cl[1].dependent


def test_status_annotations_are_stripped():
    s = "1. (Currently Amended) A device. 2. (Original) The device of claim 1. 3. (New) A kit."
    cl = parse_claims(s)
    assert cl[0].text == "A device." and cl[1].text == "The device of claim 1." and cl[2].text == "A kit."
    assert not any(c.cancelled for c in cl)


@pytest.mark.parametrize("dep_text", [
    "The device according to any one of the preceding claims.",
    "The device of any of claims 1 to 3.",
    "The device as recited in claims 1-2.",
    "Apparatus according to claim 1 wherein x.",
])
def test_dependent_forms(dep_text):
    cl = parse_claims(f"1. A device. 2. {dep_text}")
    assert cl[1].dependent


def test_preamble_before_claim_one():
    cl = parse_claims("What is claimed is: 1. A device. 2. The device of claim 1.")
    assert [c.num for c in cl] == [1, 2] and cl[0].text == "A device."


def test_spaces_around_number():
    cl = parse_claims("1 . A device. 2 . The device of claim 1.")
    assert [c.num for c in cl] == [1, 2]


@pytest.mark.parametrize("s", [None, "", "   ", "no numbered claims here"])
def test_empty_or_unparseable(s):
    st = claim_stats(s)
    assert st["n_claims"] == 0 and st["claim1_text"] is None and st["claims_parse_ok"] is False


def test_numbers_must_increase_by_one():
    # claim 2 is missing: we do not jump to 3, claim 1 absorbs the rest (parse stays conservative)
    cl = parse_claims("1. A device with 3. Parts. 3. A method.")
    assert [c.num for c in cl] == [1]


def test_range_with_period_after_first_number():
    # real HUPD form: "1.-15. (canceled) 16. A method ..."
    s = "1.-15. (canceled) 16. A method for simulating a blood flow. 17. The method of claim 16."
    st = claim_stats(s)
    assert st["claims_parse_ok"] and st["claim1_cancelled_in_pub"] and st["first_live_claim"] == 16
    assert st["n_claims"] == 2


def test_parenthesis_numbering():
    # real HUPD form: "1) A method ... a) receiving ...; b) analysing ... 2) The method of claim 1"
    s = "1) A method including the steps of: a) receiving a signal; b) analysing it. 2) The method of claim 1, wherein x."
    cl = parse_claims(s)
    assert [c.num for c in cl] == [1, 2]
    assert cl[0].text.startswith("A method including") and cl[0].text.endswith("analysing it.")
    assert cl[1].dependent


def test_parenthesised_reference_is_not_a_boundary():
    # "(2) The" is preceded by "(", not by whitespace: not a boundary
    cl = parse_claims("1. A device of formula (2) The rest. 2. The device of claim 1.")
    assert [c.num for c in cl] == [1, 2] and cl[0].text == "A device of formula (2) The rest."
