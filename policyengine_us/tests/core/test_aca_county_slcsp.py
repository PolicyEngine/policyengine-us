"""Exercise raw plan joins and geographic exclusions before packaging benchmarks."""

import io
import runpy
from pathlib import Path
from zipfile import ZipFile

import pytest

# This offline tool needs no tax-benefit system. Importing policyengine_us
# would initialize the whole model when running just the builder tests.
builder = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "tools/aca/build_county_slcsp.py")
)
county_quotes = builder["county_quotes"]
federal_groups = builder["federal_groups"]


def test_landscape_columns_and_shared_strings():
    labels = [
        "State Code",
        "FIPS County Code",
        "Metal Level",
        "HIOS Issuer ID",
        "Plan ID (Standard Component)",
        "Rating Area",
        "Child Only Offering",
        "Premium Adult Individual Age 40 ",
    ]
    values = [
        "AL",
        "01001",
        "Silver",
        "12345",
        "12345AL1234567",
        "Rating Area 11",
        "Allows Adult-Only",
        "$1,010.40",
    ]
    columns = ["A", "B", "D", "F", "G", "K", "L", "AD"]
    strings = "".join(f"<si><t>{item}</t></si>" for item in labels + values)
    rows = ["<row><c/></row>"]
    for number in (2, 3):
        cells = "".join(
            f'<c r="{column}{number}" t="s"><v>{index}</v></c>'
            for index, column in enumerate(columns, start=(number - 2) * len(columns))
        )
        rows.append(f"<row>{cells}</row>")
    workbook = io.BytesIO()
    with ZipFile(workbook, "w") as book:
        book.writestr("xl/sharedStrings.xml", f'<sst xmlns="urn:test">{strings}</sst>')
        book.writestr(
            "xl/worksheets/sheet1.xml", "<worksheet>" + "".join(rows) + "</worksheet>"
        )
    archive = io.BytesIO()
    with ZipFile(archive, "w") as zipped:
        zipped.writestr("individual_market_medical.xlsx", workbook.getvalue())
    records = list(builder["landscape_rows"](archive.getvalue()))
    assert records == [
        {label.strip(): v for label, v in zip(labels, values, strict=True)}
    ]


def build(*offers):
    """Feed a small landscape, attributes and service areas through the CMS builder."""
    landscape, attributes, services = [], [], []
    for pid, premium, *options in offers:
        settings = options[0] if options else {}
        eligibility = settings.get("eligibility", "Allows Adult and Child-Only")
        zips = settings.get("zips", "")
        common = {
            "BusinessYear": "2026",
            "StateCode": "TX",
            "MarketCoverage": "Individual",
            "DentalOnlyPlan": "No",
            "IssuerId": "1",
            "ServiceAreaId": pid,
        }
        landscape.append(
            {
                "State Code": "TX",
                "Metal Level": "Silver",
                "FIPS County Code": "48201",
                "HIOS Issuer ID": "1",
                "Plan ID (Standard Component)": pid,
                "Child Only Offering": eligibility,
                "Rating Area": "Rating Area 10",
                "Premium Adult Individual Age 40": premium,
            }
        )
        plan = dict(
            **common,
            PlanId=pid + "-01",
            StandardComponentId=pid,
            MetalLevel="Silver",
            ChildOnlyOffering=eligibility,
            EHBPercentTotalPremium=settings.get("share", "1"),
        )
        attributes.extend([plan, dict(plan, PlanId=pid + "-02")])
        services.append(
            dict(
                **common,
                County="48201",
                CoverEntireState="No",
                PartialCounty="Yes" if zips else "No",
                ZipCodes=zips,
            )
        )
    groups = federal_groups(2026, landscape, attributes, services)
    return list(county_quotes(2026, groups, []))


def test_sole_plan():
    assert build(("A", 110)) == [("TX", "48201", "10", 11000, "A", 1, "ehb|sole")]


def test_equal_prices_occupy_two_places():
    assert build(("B", 100), ("A", 100), ("C", 110)) == [
        ("TX", "48201", "10", 10000, "B", 3, "ehb|tie_low")
    ]


def test_no_offer_leaves_no_county_record():
    assert build() == []
    assert build(("A", 80, {"eligibility": "Allows Child-Only"})) == []
    assert build(("A", 80, {"zips": "77001"})) == []


def test_child_only_plan_cannot_displace_adult_benchmark():
    assert build(
        ("A", 80, {"eligibility": "Allows Child-Only"}), ("B", 100), ("C", 110)
    ) == [("TX", "48201", "10", 11000, "C", 2, "ehb")]


def test_rank_after_ehb_allocation():
    assert build(("A", 586.21), ("B", 614.43, {"share": "0.9631"}), ("C", 592.05)) == [
        ("TX", "48201", "10", 59176, "B", 3, "ehb|reranked")
    ]


def test_partial_coverage_can_raise_a_sole_plan_price():
    assert build(("A", 100), ("B", 110, {"zips": "77001"})) == []


def test_uniform_price_with_varying_plan_count():
    assert build(("A", 100), ("B", 110), ("C", 120, {"zips": "77001"})) == [
        ("TX", "48201", "10", 11000, "B", None, "ehb|partial")
    ]


@pytest.mark.parametrize("share", ["", "0", "1.01"])
def test_reject_invalid_shares(share):
    with pytest.raises(ValueError, match="Invalid EHB share"):
        build(("A", 100, {"share": share}))


def test_reject_nonpositive_premium():
    with pytest.raises(ValueError):
        build(("A", 0))


def test_reject_duplicate_component():
    with pytest.raises(ValueError, match="Duplicate key"):
        build(("A", 100), ("A", 100))
