import pytest

from india_business_mcp.banks import check_ifsc_format
from india_business_mcp.server import check_pincode_format
from india_business_mcp.sources import Sources, SourceUnavailable, load_pincode_csv
from india_business_mcp.states import state_key


@pytest.mark.parametrize("code, ok", [("HDFC0000001", True), ("hdfc 0000 001", True), ("HDFC1000001", False), ("HDF0000001", False), ("1DFC0000001", False)])
def test_ifsc_format(code, ok):
    assert check_ifsc_format(code)["valid_format"] is ok


def test_ifsc_offline_bank_name():
    assert check_ifsc_format("SBIN0000001")["bank_name_offline"] == "State Bank of India"


@pytest.mark.parametrize("pin, ok", [("600004", True), ("600 004", True), ("060004", False), ("60004", False), ("60000A", False)])
def test_pin_format(pin, ok):
    assert check_pincode_format(pin)["valid_format"] is ok


def test_state_key_matches_spellings():
    assert state_key("TAMIL NADU") == state_key("Tamil Nadu") == state_key("Tamilnadu")
    assert state_key("Orissa") == state_key("Odisha")
    assert state_key("Andaman & Nicobar Islands") == state_key("Andaman and Nicobar Islands")
    assert state_key("Andhra Pradesh (before 2014 reorganisation)") == state_key("ANDHRA PRADESH")


async def test_ifsc_lookup_parses_and_caches(sources: Sources, calls):
    a = await sources.ifsc("HDFC0000001")
    b = await sources.ifsc("HDFC0000001")
    assert a == b and a["bank"] == "HDFC Bank" and a["payment_systems"]["upi"] is True
    assert len(calls) == 1


async def test_ifsc_not_found(sources: Sources):
    assert await sources.ifsc("HDFC0999999") is None


async def test_ifsc_server_error(sources: Sources):
    with pytest.raises(SourceUnavailable):
        await sources.ifsc("SBIN0999999")


async def test_pincode_lookup(sources: Sources):
    offices, source = await sources.pincode("600004")
    assert source == "api.postalpincode.in"
    assert [o["name"] for o in offices] == ["Mylapore", "Mandaveli"]
    assert (await sources.pincode("999999"))[0] == []


async def test_network_down(offline_sources: Sources):
    with pytest.raises(SourceUnavailable):
        await offline_sources.pincode("600004")


def test_csv_directory(tmp_path):
    p = tmp_path / "pins.csv"
    p.write_text(
        "circlename,regionname,divisionname,officename,pincode,officetype,delivery,district,statename,latitude,longitude\n"
        "Tamilnadu Circle,Chennai City,Chennai City Central,Mylapore H.O,600004,HO,Delivery,CHENNAI,TAMIL NADU,13.03,80.26\n",
        encoding="utf-8",
    )
    table = load_pincode_csv(str(p))
    assert table["600004"][0]["name"] == "Mylapore H.O"
    assert table["600004"][0]["state"] == "TAMIL NADU"


async def test_csv_is_used_instead_of_api(tmp_path, calls):
    p = tmp_path / "pins.csv"
    p.write_text("officename,pincode,statename,district\nMylapore H.O,600004,TAMIL NADU,CHENNAI\n", encoding="utf-8")
    s = Sources(ifsc_base="https://ifsc.test", pincode_base="https://pin.test", pincode_csv=str(p), ifsc_csv="")
    offices, source = await s.pincode("600004")
    assert source == "local pincode directory CSV" and offices[0]["district"] == "CHENNAI"
    hits, _ = await s.post_offices_by_name("mylapore")
    assert len(hits) == 1
