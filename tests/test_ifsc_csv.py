"""Offline IFSC lookups from a local copy of Razorpay's IFSC.csv release file."""

import pytest
from mcp import Client

from india_business_mcp.server import create_server
from india_business_mcp.sources import IFSC_CSV_SOURCE, IfscTable, Sources

# Same header and value style as the real file: empty BANK on some rows, "NA" and empty
# values, quoted addresses with commas, booleans as true/false.
SAMPLE = """BANK,IFSC,BRANCH,CENTRE,DISTRICT,STATE,ADDRESS,CONTACT,IMPS,RTGS,CITY,ISO3166,NEFT,MICR,UPI,SWIFT
,AANB0000001,RTGS-HO,SURAT,SURAT,GUJARAT,"2ND FLOOR,MAHAVIR SHOPPING CENTRE,KATARGAM,SURAT 395004",+912612536772,true,true,SURAT,IN-GJ,true,,false,
HDFC Bank,HDFC0000001,TULSIANI CHMBRS - NARIMAN PT,MUMBAI,MUMBAI,MAHARASHTRA,"101-104 TULSIANI CHAMBERS, NARIMAN POINT, MUMBAI 400021",+919890603333,true,true,GREATER MUMBAI,IN-MH,true,400240003,true,HDFCINBB
,SBIN0000691,NEW DELHI MAIN BRANCH,DELHI,NEW DELHI,DELHI,"11 PARLIAMENT STREET, NEW DELHI 110001",NA,true,true,NEW DELHI,IN-DL,true,110002087,true,NA
"""


@pytest.fixture
def ifsc_csv(tmp_path):
    p = tmp_path / "IFSC.csv"
    p.write_text(SAMPLE, encoding="utf-8")
    return str(p)


def test_table_indexes_every_row(ifsc_csv):
    t = IfscTable(ifsc_csv)
    assert len(t) == 3
    assert t.get("HDFC0999999") is None


def test_row_is_parsed(ifsc_csv):
    b = IfscTable(ifsc_csv).get("HDFC0000001")
    assert b["bank"] == "HDFC Bank" and b["branch"] == "TULSIANI CHMBRS - NARIMAN PT"
    assert b["address"] == "101-104 TULSIANI CHAMBERS, NARIMAN POINT, MUMBAI 400021"
    assert b["state"] == "MAHARASHTRA" and b["micr"] == "400240003" and b["swift"] == "HDFCINBB"
    assert b["payment_systems"] == {"neft": True, "rtgs": True, "imps": True, "upi": True}
    assert b["source"] == IFSC_CSV_SOURCE


def test_missing_values_and_bank_name_fallback(ifsc_csv):
    t = IfscTable(ifsc_csv)
    sbi = t.get("SBIN0000691")
    assert sbi["bank"] == "State Bank of India"  # empty BANK column, filled from the bank code
    assert sbi["contact"] is None and sbi["swift"] is None  # "NA"
    aanb = t.get("AANB0000001")
    assert aanb["bank"] is None and aanb["bank_code"] == "AANB"
    assert aanb["micr"] is None and aanb["payment_systems"]["upi"] is False


def test_rejects_other_files(tmp_path):
    p = tmp_path / "other.csv"
    p.write_text("pincode,officename\n600004,Mylapore\n")
    with pytest.raises(ValueError, match="IFSC"):
        IfscTable(str(p))


def test_env_var_is_used(ifsc_csv, monkeypatch):
    monkeypatch.setenv("INDIA_IFSC_CSV", ifsc_csv)
    assert Sources(pincode_csv="").ifsc_table is not None


async def test_tool_uses_csv_without_network(ifsc_csv, calls):
    import httpx

    from conftest import make_handler

    client = httpx.AsyncClient(transport=httpx.MockTransport(make_handler(calls, fail=True)))
    src = Sources(client, ifsc_base="https://ifsc.test", pincode_base="https://pin.test", pincode_csv="", ifsc_csv=ifsc_csv)
    async with Client(create_server(src)) as c:
        r = (await c.call_tool("lookup_ifsc", {"ifsc": "hdfc0000001"})).structured_content
        assert r["found"] and r["bank"] == "HDFC Bank" and r["source"] == IFSC_CSV_SOURCE
        r = (await c.call_tool("lookup_ifsc", {"ifsc": "HDFC0999999"})).structured_content
        assert r["found"] is False and "local IFSC file" in r["errors"][0]
    assert calls == []  # no HTTP request was made


@pytest.mark.parametrize("value", ["", "  ", "${user_config.ifsc_csv}"])
def test_unset_values_mean_online(value, monkeypatch):
    monkeypatch.setenv("INDIA_IFSC_CSV", value)
    monkeypatch.setenv("INDIA_PINCODE_CSV", value)
    s = Sources()
    assert s.ifsc_table is None and s.pincode_table is None and s.load_warnings == []


def test_bad_file_falls_back_to_online(tmp_path, capsys):
    s = Sources(ifsc_csv=str(tmp_path / "missing.csv"), pincode_csv="")
    assert s.ifsc_table is None
    assert len(s.load_warnings) == 1 and "online IFSC service" in s.load_warnings[0]
    assert "INDIA_IFSC_CSV" in capsys.readouterr().err


async def test_setup_warning_reaches_the_tool_result(tmp_path, calls):
    import httpx

    from conftest import make_handler

    client = httpx.AsyncClient(transport=httpx.MockTransport(make_handler(calls)))
    src = Sources(client, ifsc_base="https://ifsc.test", pincode_base="https://pin.test", pincode_csv="", ifsc_csv=str(tmp_path / "nope.csv"))
    async with Client(create_server(src)) as c:
        r = (await c.call_tool("lookup_ifsc", {"ifsc": "HDFC0000001"})).structured_content
        assert r["found"] and r["source"] == "ifsc.razorpay.com"
        assert "INDIA_IFSC_CSV" in r["setup_warnings"][0]
