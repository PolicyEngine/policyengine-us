"""Build county-wide monthly ACA benchmarks from the files in sources.csv.

Run python policyengine_us/tools/aca/build_county_slcsp.py SOURCE_DIRECTORY.
Needs openpyxl and Poppler's pdftotext. The archives stay in memory.
"""

import argparse
import csv
import hashlib
import io
import re
import subprocess
import unicodedata
import zipfile
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree

import openpyxl

HERE = Path(__file__).resolve().parent
GEO = HERE.parents[1] / "parameters/gov/hhs/medicaid/geography"
YEARS = (2026, 2027)


def require(condition, context):
    if not condition:
        raise ValueError(context)


def insert(mapping, key, value):
    require(key not in mapping, f"Duplicate key {key}")
    mapping[key] = value


def csv_rows(data, encoding="utf-8-sig", delimiter=","):
    return csv.DictReader(io.StringIO(data.decode(encoding)), delimiter=delimiter)


def sheet(data, name, first, last_column=None):
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        yield from book[name].iter_rows(
            min_row=first, max_col=last_column, values_only=True
        )
    finally:
        book.close()


def unzip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        (name,) = archive.namelist()
        return archive.read(name)


def normalize(name):
    return re.sub("[^A-Z0-9]", "", unicodedata.normalize("NFKD", name.upper()))


def effective_areas(year):
    areas = {}
    for row in csv_rows((GEO / "aca_rating_areas.csv").read_bytes()):
        insert(areas, row["county"], row["rating_area"])
    changes = csv_rows((GEO / "aca_rating_area_corrections.csv").read_bytes())
    seen = set()
    for row in sorted(changes, key=lambda r: int(r["start_year"])):
        if int(row["start_year"]) <= year:
            key = row["county"], row["start_year"]
            require(key not in seen, key)
            seen.add(key)
            areas[row["county"]] = row["rating_area"]
    lookup = {}
    for county, area in areas.items():
        insert(lookup, normalize(county), (county, area))
    return lookup


def cents(dollars):
    amount = Decimal(str(dollars).replace(",", "").lstrip("$"))
    require(amount.is_finite() and amount > 0, dollars)
    result = int((amount * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    require(result > 0, dollars)
    return result


class Offer(NamedTuple):
    plan: str
    ehb: int
    gross: int
    share: Decimal | None = None
    zips: frozenset = frozenset()


def rank(offers, field="ehb"):
    """Equal prices occupy distinct places. Use the sole plan if necessary."""
    ordered = sorted(offers, key=lambda x: (getattr(x, field), x.plan))
    if not ordered:
        return None, ""
    second = ordered[min(1, len(ordered) - 1)]
    price = getattr(second, field)
    tie = ""
    if sum(getattr(x, field) == price for x in ordered) > 1:
        tie = "tie_low" if getattr(ordered[0], field) == price else "tie_second"
    return second, tie


def medical(rows, year):
    for row in rows:
        require(int(row["BusinessYear"]) == year, year)
        if row["MarketCoverage"] == "Individual" and row["DentalOnlyPlan"] == "No":
            yield row


def silver_plans(rows, year):
    plans = {}
    for row in medical(rows, year):
        plan = row["StandardComponentId"]
        if row["MetalLevel"] != "Silver" or row["PlanId"] != plan + "-01":
            continue
        if row["ChildOnlyOffering"] == "Allows Child-Only":
            continue
        require(
            row["ChildOnlyOffering"]
            in ("Allows Adult and Child-Only", "Allows Adult-Only"),
            plan,
        )
        share = row["EHBPercentTotalPremium"]
        require(
            share and Decimal(share).is_finite() and 0 < Decimal(share) <= 1,
            f"Invalid EHB share for {plan}",
        )
        insert(plans, plan, row)
    return plans


def service_areas(rows, year):
    services = defaultdict(dict)
    for row in medical(rows, year):
        counties = services[row["IssuerId"], row["ServiceAreaId"]]
        county = "" if row["CoverEntireState"] == "Yes" else row["County"]
        zips = frozenset(z.strip() for z in row["ZipCodes"].split(",") if z.strip())
        require(bool(zips) == (row["PartialCounty"] == "Yes"), row)
        require(all(re.fullmatch("[0-9]{5}", z) for z in zips), zips)
        require(county or row["CoverEntireState"] == "Yes", row)
        insert(counties, county, zips)
    return services


def offer(plan, gross, zips):
    share = Decimal(plan["EHBPercentTotalPremium"])
    amount = Decimal(str(gross).replace(",", "").lstrip("$"))
    return Offer(
        plan["StandardComponentId"], cents(amount * share), cents(amount), share, zips
    )


def federal_groups(year, landscape, attributes, service):
    plans = silver_plans(attributes, year)
    services = service_areas(service, year)
    groups = defaultdict(dict)
    for row in landscape:
        state = row["State Code"]
        if (
            state in {"AK", "NE"}
            or row["Metal Level"] != "Silver"
            or row["Child Only Offering"] == "Allows Child-Only"
        ):
            continue
        fips = row["FIPS County Code"]
        pid = row["Plan ID (Standard Component)"]
        plan = plans[pid]
        require(
            (state, str(row["HIOS Issuer ID"]), row["Child Only Offering"])
            == (plan["StateCode"], plan["IssuerId"], plan["ChildOnlyOffering"]),
            pid,
        )
        counties = services[plan["IssuerId"], plan["ServiceAreaId"]]
        zips = counties.get(fips, counties.get(""))
        require(zips is not None, (pid, fips))
        area = row["Rating Area"].split()[-1]
        insert(
            groups[state, fips, area],
            pid,
            offer(plan, row["Premium Adult Individual Age 40"], zips),
        )
    return groups


def landscape_rows(data):
    """Stream only the columns needed from the two verified CMS workbooks.

    The sheets contain about 14 million cells each. Read the shared strings
    as XML, then scan the fixed-format rows up through AD (age 40). Check
    the headers so a layout change fails before ranking any plans.
    """
    columns = {
        b"A": "State Code",
        b"B": "FIPS County Code",
        b"D": "Metal Level",
        b"F": "HIOS Issuer ID",
        b"G": "Plan ID (Standard Component)",
        b"K": "Rating Area",
        b"L": "Child Only Offering",
        b"AD": "Premium Adult Individual Age 40",
    }
    cell = re.compile(
        rb'<c r="(' + b"|".join(columns) + rb')\d+"([^>]*)><v>([^<]*)</v>'
    )
    with zipfile.ZipFile(io.BytesIO(unzip(data))) as book:
        shared = []
        with book.open("xl/sharedStrings.xml") as strings:
            for _, tag in ElementTree.iterparse(strings):
                if tag.tag.endswith("}si"):
                    shared.append("".join(tag.itertext()).strip())
                    tag.clear()

        with book.open("xl/worksheets/sheet1.xml") as sheet_file:
            buffer = b""
            number = 0
            while block := sheet_file.read(1024 * 1024):
                rows = (buffer + block).split(b"</row>")
                buffer = rows.pop()
                for row in rows:
                    number += 1
                    if number == 1:
                        continue
                    values = {
                        key: shared[int(v)] if b't="s"' in attributes else v.decode()
                        for key, attributes, v in cell.findall(
                            row.split(b'</c><c r="AE', 1)[0]
                        )
                    }
                    if number == 2:
                        require(values == columns, values)
                    elif values[b"D"] == "Silver":
                        yield {columns[k]: v for k, v in values.items()}
            require(number > 2, "Empty CMS landscape")


def federal(year, read):
    suffix = str(year)[-2:]
    return federal_groups(
        year,
        landscape_rows(read(f"land{suffix}.zip")),
        csv_rows(unzip(read(f"attrib{suffix}.zip"))),
        csv_rows(unzip(read(f"service{suffix}.zip"))),
    )


def georgia(year, files, read, census):
    def puf(kind):
        (name,) = [f for f in files if f.startswith(kind + "-")]
        return csv_rows(read(name))

    areas = {}
    for area, name in re.findall(
        r"<p>Rating Area (\d+)</p></td><td><p>([^<]+)</p>", read("ga-gra.html").decode()
    ):
        # CMS spells Haralson "Heralson".
        insert(areas, normalize(name).replace("HERALSON", "HARALSON"), area)
    counties = {
        fips: areas[normalize(name.removesuffix(" County"))]
        for fips, name in census.items()
        if fips.startswith("13")
    }
    require(len(counties) == len(areas) == 159, "Georgia areas")
    plans = silver_plans(puf("PLAN"), year)
    services = service_areas(puf("SA"), year)
    rates = {}
    for row in puf("RATE"):
        pid = row["PlanId"]
        if pid not in plans or row["Age"] != "40":
            continue
        require(
            int(row["BusinessYear"]) == year
            and row["IssuerId"] == plans[pid]["IssuerId"],
            pid,
        )
        require(
            row["RateEffectiveDate"] == f"{year}-01-01"
            and row["RateExpirationDate"] == f"{year}-12-31",
            pid,
        )
        insert(rates, (pid, row["RatingAreaId"].split()[-1]), row["IndividualRate"])
    groups = defaultdict(dict)
    for pid, plan in plans.items():
        require(
            plan["CSRVariationType"] == "Standard Silver On Exchange Plan"
            and plan["QHPNonQHPTypeId"] in ("Both", "On the Exchange"),
            pid,
        )
        require(
            plan["PlanEffectiveDate"] == f"{year}-01-01"
            and plan["PlanExpirationDate"] == f"{year}-12-31",
            pid,
        )
        service = services[plan["IssuerId"], plan["ServiceAreaId"]]
        require(service, pid)
        for fips in counties if "" in service else service:
            area = counties[fips]
            insert(
                groups["GA", fips, area],
                pid,
                offer(plan, rates[pid, area], service.get(fips, service.get(""))),
            )
    return groups


def common(values):
    distinct = set(values)
    return distinct.pop() if len(distinct) == 1 else None


def county_quotes(year, groups, audit):
    """Only promote a union price that holds both inside and outside partial service."""
    for (state, fips, area), plans in sorted(groups.items()):
        offers = list(plans.values())
        second, tie = rank(offers)
        full = [p for p in offers if not p.zips]
        whole, _ = rank(full)
        if whole is None:
            continue
        gross, _ = rank(offers, "gross")
        flags = ["ehb"]
        if len(offers) == 1:
            flags.append("sole")
        if tie:
            flags.append(tie)
        if second.plan != gross.plan:
            flags.append("reranked")
        zips = sorted(set().union(*(p.zips for p in offers)))
        if zips:
            flags.append("partial")
        local = {
            z: rank(p for p in offers if not p.zips or z in p.zips)[0] for z in zips
        }
        if state == "GA":
            flags.extend(["derived", "certified"])
            audit.append(
                {
                    "year": year,
                    "county_fips": fips,
                    "rating_area": area,
                    "union_plan_count": len(offers),
                    "plan_id": second.plan,
                    "age40_ehb_cents": second.ehb,
                    "ranked_plan_gross_cents": second.gross,
                    "ehb_fraction": second.share,
                    "gross_second_cents": gross.gross,
                    "gross_second_id": gross.plan,
                    "full_county_second_cents": whole.ehb,
                    "full_county_id": whole.plan,
                    "partial_zip_quotes": "|".join(
                        f"{z}={p.ehb}/{p.plan}" for z, p in local.items()
                    ),
                }
            )
        prices = [whole, second, *local.values()]
        if common(p.ehb for p in prices) is None:
            continue
        yield (
            state,
            fips,
            area,
            second.ehb,
            common(p.plan for p in prices),
            None if zips else len(offers),
            "|".join(flags),
        )


def pdf_text(data):
    return subprocess.run(
        ["pdftotext", "-layout", "-", "-"], input=data, capture_output=True, check=True
    ).stdout.decode()


def pennsylvania(year, read, census):
    text = pdf_text(read(f"PA{year % 100}.pdf"))
    require(f"Pennie {year}" in text and "EHB Portion Only" in text, year)
    rows = {}
    pattern = re.compile(
        r"^\s*([A-Za-z ]*?)\s+(42\d{3})\s+\$[\d,.]+\s+[\d.]+%\s+"
        r"(\d{5}PA\d{7})_Rating Area (\d+)\s+.+\$([\d,]+\.\d{2})\s+(?:YES|NO)\s*$"
    )
    for line in text.splitlines():
        if "_Rating Area" not in line:
            continue
        name, fips, plan, area, rate = pattern.fullmatch(line).groups()
        flags = "ehb_only|status_unspecified"
        if fips == "42027":
            name = "Centre"
            flags += "|two_zip_groups_agree"
        require(normalize(name + " County") == normalize(census[fips]), (name, fips))
        row = ("PA", fips, area, cents(rate), plan, None, flags)
        if fips in rows:
            require(fips == "42027" and rows[fips] == row, row)
        rows[fips] = row
    require(len(rows) == 67 and text.count("_Rating Area") == 68, year)
    return rows.values()


def connecticut(read, census):
    for row in csv_rows(read("CTfips.txt"), delimiter="|"):
        insert(census, row["STATEFP"] + row["COUNTYFP"], row["COUNTYNAME"])
    codes = {
        name.removesuffix(" County"): key
        for key, name in census.items()
        if key.startswith("09") and name.endswith(" County")
    }
    page = pdf_text(read("CT26.pdf")).split("\f")[0]
    require("EHB Adjusted" in page, "Connecticut age table")
    header = re.search(r"^Age Band\s+(.+)$", page, re.MULTILINE)[1]
    names = re.split(r"\s{2,}", header.strip())
    rates = re.search(r"^\s*40\s+(.+)$", page, re.MULTILINE)[1].split()
    require(len(names) == 8 and set(names) == set(codes), names)
    for name, rate in zip(names, rates, strict=True):
        yield (
            "CT",
            codes[name],
            None,
            cents(rate),
            None,
            None,
            "ehb_adjusted|status_unspecified|legacy_county|area_from_model",
        )


def california(read, census):
    """Check both rankings in each ZIP, including ties at the selected price."""

    def silver(file):
        for row in sheet(read(file), "2026 QHP Individual Rates", 8):
            if row[2] == "40" and row[6] == "Silver":
                yield row

    gross = {}
    for row in silver("ca26g.xlsx"):
        insert(gross, (row[0], row[1]), cents(row[3]))
    rates = {}
    for row in silver("ca26.xlsx"):
        key = int(row[1].split()[-1]), row[5], row[9]
        insert(rates, key, Offer(row[0], cents(row[3]), gross[row[0], row[1]]))
    available = defaultdict(set)
    for row in sheet(read("caz26.xlsx"), "Service Areas", 2):
        if "Silver" in row[14]:
            # A repeated network listing is still a single plan.
            available[row[4], row[5], row[6], str(row[7])].add(
                (row[4], str(row[3]), row[14])
            )
    counties = defaultdict(dict)
    ties = Counter()
    for row in sheet(read("caz26.xlsx"), "Pivot", 10):
        if not isinstance(row[1], int):
            continue
        area, name, code, zip5 = row[1:5]
        fips = "06" + code
        require(normalize(name + " County") == normalize(census[fips]), (name, fips))
        offers = [rates[key] for key in available.pop((area, name, code, zip5), ())]
        require(len({p.plan for p in offers}) == len(offers), (fips, zip5))
        second, ehb_tie = rank(offers)
        _, gross_tie = rank(offers, "gross")
        ties["ehb"] += bool(ehb_tie)
        ties["gross"] += bool(gross_tie)
        insert(
            counties[fips], zip5, (str(area), second, len(offers), ehb_tie, gross_tie)
        )
    require(not available and len(counties) == 58, "Unmatched California ZIPs")
    print(
        "California ZIPs",
        sum(map(len, counties.values())),
        "second-price ties",
        dict(ties),
    )
    for fips, quotes in counties.items():
        areas, plans, counts, ehb_ties, gross_ties = zip(*quotes.values())
        if not all(plans) or not common(areas) or not common(p.ehb for p in plans):
            continue
        flags = [
            "zip_derived",
            "status_unspecified",
            "ehb_adjusted",
            "uniform_in_area_county",
        ]
        if any(ehb_ties):
            flags.append("ehb_tie")
        if any(gross_ties):
            flags.append("gross_tie")
        if min(counts) == 1:
            flags.append("sole")
        yield (
            "CA",
            fips,
            areas[0],
            plans[0].ehb,
            common(p.plan for p in plans),
            common(counts),
            "|".join(flags),
        )


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build(read_bytes):
    files = defaultdict(dict)
    hashes = {}
    for row in csv_rows((HERE / "sources.csv").read_bytes()):
        name = row["file"]
        insert(files[row["source_id"]], name, row["sha256"])
        require(hashes.setdefault(name, row["sha256"]) == row["sha256"], name)

    def read(name):
        data = read_bytes(name)
        require(
            hashlib.sha256(data).hexdigest() == hashes[name],
            f"Unexpected SHA-256 for {name}",
        )
        return data

    census = {}
    for row in csv_rows(read("census.csv"), "latin-1"):
        if row["SUMLEV"] == "050":
            insert(census, row["STATE"] + row["COUNTY"], row["CTYNAME"])
    output = {}
    audit = []
    for year in YEARS:
        areas = effective_areas(year)
        sources = {
            "pa": pennsylvania(year, read, census),
            "ga": county_quotes(
                year, georgia(year, files[f"ga-{year}"], read, census), audit
            ),
        }
        if year == 2026:
            sources.update(ct=connecticut(read, census), ca=california(read, census))
        sources["cms"] = county_quotes(year, federal(year, read), audit)
        for publisher, records in sources.items():
            source_id = f"{publisher}-{year}"
            require(source_id in files, source_id)
            for state, fips, area, price, plan, count, flags in records:
                county, mapped_area = areas[normalize(census[fips] + state)]
                require(
                    re.fullmatch(r"\d{5}", fips) and county.endswith("_" + state),
                    county,
                )
                require(
                    area == mapped_area or (state == "CT" and area is None),
                    (county, area, mapped_area),
                )
                require(price > 0 and int(mapped_area) > 0, county)
                insert(
                    output,
                    (year, state, fips, mapped_area),
                    {
                        "year": year,
                        "state": state,
                        "county_fips": fips,
                        "rating_area": mapped_area,
                        "county": county,
                        "age40_ehb_cents": price,
                        "plan_id": plan,
                        "plan_count": count,
                        "source_id": source_id,
                        "flags": flags,
                    },
                )
            print(source_id, sum(r["source_id"] == source_id for r in output.values()))
    records = [output[key] for key in sorted(output)]
    require(
        len({(r["year"], r["county"]) for r in records}) == len(records),
        "Ambiguous county",
    )
    write_csv(GEO / "aca_county_slcsp.csv", records)
    write_csv(HERE / "georgia_audit.csv", audit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    build(lambda name: (args.directory / name).read_bytes())
