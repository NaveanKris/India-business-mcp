import datetime as dt

import pytest

from india_business_mcp.registrations import validate_cin, validate_tan, validate_udyam

# CINs of large listed companies, as printed in their annual reports.
PUBLISHED_CINS = ["L17110MH1973PLC019786", "L85110KA1981PLC013115", "L16005WB1910PLC001985"]


@pytest.mark.parametrize("cin", PUBLISHED_CINS)
def test_published_cins_pass(cin):
    r = validate_cin(cin)
    assert r["valid_format"], r["errors"]
    assert r["warnings"] == []


def test_cin_is_decoded():
    r = validate_cin(" l17110-mh1973-plc019786 ")
    assert r["cin"] == "L17110MH1973PLC019786"
    assert r["listed"] is True and r["listing_status"] == "Listed"
    assert r["industry_code"] == "17110"
    assert r["state"] == "Maharashtra"
    assert r["year_of_incorporation"] == 1973
    assert r["company_type"] == "Public limited company"
    assert r["registration_number"] == "019786"


@pytest.mark.parametrize(
    "cin, fragment",
    [
        ("L17110MH1973PLC01978", "21 characters"),
        ("X17110MH1973PLC019786", "L or U"),
        ("L1711OMH1973PLC019786", "L or U"),  # letter O instead of zero
        ("L17110MH1773PLC019786", "not possible"),
        ("L17110MH1973PLC000000", "000000"),
    ],
)
def test_bad_cins(cin, fragment):
    r = validate_cin(cin)
    assert not r["valid_format"]
    assert any(fragment in e for e in r["errors"]), r["errors"]


def test_future_year_rejected():
    year = dt.date.today().year + 1
    assert not validate_cin(f"U72200KA{year}PTC123456")["valid_format"]


def test_unknown_cin_codes_are_warnings_not_errors():
    r = validate_cin("U72200ZZ2010XYZ123456")
    assert r["valid_format"]
    assert r["state"] is None and r["company_type"] is None
    assert len(r["warnings"]) == 2


@pytest.mark.parametrize("tan, ok", [("MUMA12345B", True), ("muma 12345 b", True), ("MUM112345B", False), ("MUMA1234B", False)])
def test_tan(tan, ok):
    r = validate_tan(tan)
    assert r["valid_format"] is ok
    if ok:
        assert r["jurisdiction_code"] == "MUM" and r["name_initial"] == "A"


@pytest.mark.parametrize(
    "value, ok",
    [
        ("UDYAM-MH-26-0012345", True),
        ("udyam mh 26 0012345", True),
        ("UDYAM-MH-26-001234", False),
        ("UDYAM-M1-26-0012345", False),
        ("UDYAM-MH-26-0000000", False),
        ("UAM-MH-26-0012345", False),
    ],
)
def test_udyam(value, ok):
    r = validate_udyam(value)
    assert r["valid_format"] is ok, r["errors"]
    if ok:
        assert r["udyam"] == "UDYAM-MH-26-0012345"
        assert r["state_code"] == "MH" and r["district_code"] == "26"
