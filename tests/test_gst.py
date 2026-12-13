import pytest

from india_business_mcp.gst import gstin_check_char, validate_gstin, validate_pan

# Sample GSTINs widely used in GST documentation and tutorials.
PUBLISHED_SAMPLES = ["27AAPFU0939F1ZV", "29AAGCB7383J1Z4"]


@pytest.mark.parametrize("gstin", PUBLISHED_SAMPLES)
def test_published_samples_pass(gstin):
    r = validate_gstin(gstin)
    assert r["valid_format"], r["errors"]
    assert r["checksum_ok"]


def test_parts_are_decoded():
    r = validate_gstin(" 27aapfu0939f1zv ")
    assert r["gstin"] == "27AAPFU0939F1ZV"
    assert r["state"] == "Maharashtra"
    assert r["pan"] == "AAPFU0939F"
    assert r["pan_holder_type"] == "Firm / Limited Liability Partnership"
    assert r["entity_number"] == "1"


def test_typo_is_caught_by_check_digit():
    r = validate_gstin("27AAPFU0939F1ZW")
    assert not r["valid_format"]
    assert any("Check digit" in e for e in r["errors"])


def test_single_character_change_always_detected():
    base = "33ABCCE1234F1Z"
    good = base + gstin_check_char(base)
    assert validate_gstin(good)["valid_format"]
    for i in range(14):
        for ch in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if ch == good[i]:
                continue
            changed = good[:i] + ch + good[i + 1 :]
            assert not validate_gstin(changed)["checksum_ok"], changed


@pytest.mark.parametrize(
    "gstin, fragment",
    [
        ("27AAPFU0939F1Z", "15 characters"),
        ("27AAPFU0939F1Z@", "Only 0-9"),
        ("00AAPFU0939F1ZV", "not a valid GST state code"),
        ("2712345678901ZV", "Embedded PAN"),
    ],
)
def test_bad_gstins(gstin, fragment):
    r = validate_gstin(gstin)
    assert not r["valid_format"]
    assert any(fragment in e for e in r["errors"]), r["errors"]


def test_non_z_14th_char_is_a_warning():
    base = "33ABCCE1234F1D"
    r = validate_gstin(base + gstin_check_char(base))
    assert r["valid_format"]
    assert r["warnings"]


def test_pan():
    assert validate_pan("abcde1234f")["valid_format"] is False  # 'D' is not a holder type
    ok = validate_pan("ABCPE1234F")
    assert ok["valid_format"] and ok["holder_type"] == "Individual"
    assert not validate_pan("ABCPE12345")["valid_format"]
    assert not validate_pan("ABC")["valid_format"]
