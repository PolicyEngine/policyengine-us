"""Invariants for state EITCs that recompute or replace the federal credit.

Maryland (Md. Code Tax-Gen. 10-704(c)(3)) and Maine (36 M.R.S. 5219-S(5)-(6))
recompute the federal EITC for childless filers without the federal minimum
age. New Jersey (P.L. 2021, c.130, section 1a(4)) pays 40% of the federal
childless maximum to a childless filer at least 18 who is ineligible for the
federal credit "due to age requirements" and meets "all qualifications,
except for the minimum or maximum age". None of them waives 26 U.S.C.
32(c)(1)(C), which denies the credit to anyone who claims the benefits of
section 911.

Each batch mixes households in the three states, with and without children,
across ages on both sides of the federal age limits, earnings and unemployment
compensation on both sides of the phase-out, SSN status, take-up and section
911 exclusions. The Hypothesis version is in
test_state_eitc_federal_qualifications_property.py.
"""

import numpy as np

from policyengine_us import Simulation

STATES = ("NJ", "MD", "ME")

TAX_UNIT_OUTPUTS = [
    "eitc",
    "eitc_eligible",
    "tax_unit_is_required_to_file",
    "would_file_taxes_voluntarily",
    "would_file_if_eligible_for_refundable_credit",
    "eitc_marital_eligible",
    "eitc_child_count",
    "eitc_phased_in",
    "eitc_maximum",
    "eitc_reduction",
    "filer_meets_eitc_identification_requirements",
    "nj_eitc",
    "nj_childless_eitc_age_eligible",
    "federal_eitc_without_age_minimum",
    "md_eitc",
    "me_pro_forma_childless_eitc",
    "me_eitc",
]


def build_situation(households, year):
    people, tax_units, marital_units = {}, {}, {}
    groups = {"households": {}, "spm_units": {}, "families": {}}
    for i, h in enumerate(households):
        head = f"head_{i}"
        people[head] = {
            "age": {year: h["head_age"]},
            "employment_income": {year: h["wages"]},
            "unemployment_compensation": {year: h["unemployment"]},
            "is_full_time_college_student": {year: h["student"]},
            "ssn_card_type": {year: "CITIZEN" if h["ssn"] else "OTHER_NON_CITIZEN"},
        }
        members = [head]
        marital_units[f"marital_unit_{i}"] = {"members": [head]}
        if h["spouse_age"] is not None:
            spouse = f"spouse_{i}"
            people[spouse] = {"age": {year: h["spouse_age"]}}
            members.append(spouse)
            marital_units[f"marital_unit_{i}"]["members"].append(spouse)
        for j, age in enumerate(h["child_ages"]):
            child = f"child_{i}_{j}"
            people[child] = {"age": {year: age}}
            members.append(child)
            marital_units[f"marital_unit_{i}_{j}"] = {"members": [child]}
        tax_units[f"tax_unit_{i}"] = {
            "members": members,
            "foreign_earned_income_exclusion": {year: h["exclusion"]},
            "takes_up_eitc": {year: h["takes_up"]},
        }
        groups["households"][f"household_{i}"] = {
            "members": members,
            "state_code": {year: h["state"]},
        }
        groups["spm_units"][f"spm_unit_{i}"] = {"members": members}
        groups["families"][f"family_{i}"] = {"members": members}
    return {
        "people": people,
        "tax_units": tax_units,
        "marital_units": marital_units,
        **groups,
    }


def meets_federal_age(h, year):
    """Whether the head or spouse meets the federal childless age range."""
    if year == 2021:
        minimum, student_minimum, ceiling = 19, 24, np.inf
    else:
        minimum, student_minimum, ceiling = 25, 25, 65
    head_minimum = student_minimum if h["student"] else minimum
    if head_minimum <= h["head_age"] < ceiling:
        return True
    # The spouse is never a full-time student in these households.
    spouse = h["spouse_age"]
    return spouse is not None and minimum <= spouse < ceiling


def head_or_spouse_age_in(h, minimum, ceiling):
    """Whether the head or spouse is aged between minimum and maximum."""
    ages = [h["head_age"], h["spouse_age"]]
    return any(age is not None and minimum <= age < ceiling for age in ages)


def federal_age_ceiling(year):
    # 26 U.S.C. 32(n)(2) removed the maximum age for 2021 only.
    return np.inf if year == 2021 else 65


def maine_childless_rate(year):
    # 36 M.R.S. 5219-S(1): 20% for 2021; (1-A): 50% without a qualifying
    # child from 2022.
    return 0.2 if year == 2021 else 0.5


def calculate(households, year):
    simulation = Simulation(situation=build_situation(households, year))
    return {v: np.asarray(simulation.calculate(v, year)) for v in TAX_UNIT_OUTPUTS}


def assert_invariants(households, year, r):
    # Model outputs are float32, so comparisons allow a cent.
    tol = 0.01
    state = np.array([h["state"] for h in households])
    nj, md, me = (state == s for s in STATES)
    excludes = np.array([h["exclusion"] > 0 for h in households])
    # The children generated here all qualify before identification.
    childless = np.array([not h["child_ages"] for h in households])
    np.testing.assert_array_equal(childless, r["eitc_child_count"] == 0)
    federal_age = np.array([meets_federal_age(h, year) for h in households])
    nj_match = 0.4
    childless_maximum = r["eitc_maximum"][childless].max() if childless.any() else 0

    # Section 32(c)(1)(C): a section 911 claimant gets no federal credit and
    # no credit from any of the three states, with or without children.
    assert (r["eitc"][excludes] == 0).all()
    assert not r["nj_childless_eitc_age_eligible"][excludes].any()
    for v in ["nj_eitc", "federal_eitc_without_age_minimum", "md_eitc"]:
        assert (r[v][excludes] == 0).all(), v
    for v in ["me_pro_forma_childless_eitc", "me_eitc"]:
        assert (r[v][excludes] == 0).all(), v

    # New Jersey's two paths never overlap: the age path is only for filers
    # the federal credit turns away because of age.
    age_path = r["nj_childless_eitc_age_eligible"]
    assert not (age_path & r["eitc_eligible"]).any()
    assert not (age_path & (r["eitc"] > 0)).any()
    assert not (age_path & federal_age).any()
    assert not (age_path & ~childless).any()
    assert not (age_path & ~r["filer_meets_eitc_identification_requirements"]).any()
    # takes_up_eitc and the federal filing condition gate both routes. A claimant
    # with a zero federal payment still uses the allowable amount.
    files = (
        r["tax_unit_is_required_to_file"]
        | r["would_file_taxes_voluntarily"]
        | r["would_file_if_eligible_for_refundable_credit"]
    )
    claims = files & np.array([h["takes_up"] for h in households])
    assert (r["nj_eitc"][nj & ~claims] == 0).all()
    pro_forma = np.minimum(
        r["eitc_phased_in"],
        np.maximum(0, r["eitc_maximum"] - r["eitc_reduction"]),
    )
    eligible = nj & r["eitc_eligible"]
    regular_match = claims * nj_match * np.where(r["eitc"] > 0, r["eitc"], pro_forma)
    np.testing.assert_allclose(
        r["nj_eitc"][eligible], regular_match[eligible], atol=tol
    )
    # A filer who meets the federal age test or has a qualifying child
    # receives the regular match if eligible, and otherwise gets zero.
    federal_only = nj & (federal_age | ~childless)
    np.testing.assert_allclose(
        r["nj_eitc"][federal_only],
        np.where(eligible, regular_match, 0)[federal_only],
        atol=tol,
    )
    # Otherwise the credit is 40% of the childless maximum or nothing.
    rest = nj & ~eligible
    paid = r["nj_eitc"][rest]
    assert np.all(
        np.isclose(paid, 0, atol=tol)
        | np.isclose(paid, nj_match * childless_maximum, atol=tol)
    ), paid
    # First zero band or statutory limit in Pub. 596's childless columns
    # (nonjoint, joint). The 2026 limits are from Rev. Proc. 2025-32.
    nonjoint_limit, joint_limit = {
        2021: (21_430, 27_380),
        2022: (16_480, 22_600),
        2025: (19_100, 26_214),
        2026: (19_540, 26_820),
    }[year]
    positive_table_credit = np.array(
        [
            h["wages"] >= 1
            and h["wages"] + h["unemployment"]
            < (joint_limit if h["spouse_age"] is not None else nonjoint_limit)
            for h in households
        ]
    )
    assert not (nj & (r["nj_eitc"] > 0) & ~eligible & ~positive_table_credit).any()
    assert (r["nj_eitc"] >= 0).all()

    # Maryland's pro forma is the federal computation without the minimum
    # age: for a federally eligible filer it is never below the federal
    # credit, and equals it whenever the federal credit is paid (take-up and
    # filing only ever zero the federal credit).
    md_eligible = md & r["eitc_eligible"]
    assert (
        r["federal_eitc_without_age_minimum"][md_eligible]
        >= r["eitc"][md_eligible] - tol
    ).all()
    paid_federally = md_eligible & (r["eitc"] > 0)
    np.testing.assert_allclose(
        r["federal_eitc_without_age_minimum"][paid_federally],
        r["eitc"][paid_federally],
        atol=tol,
    )
    # Both pro formas are bounded by the federal computation's own terms.
    for v, mask in [
        ("federal_eitc_without_age_minimum", md),
        ("me_pro_forma_childless_eitc", me),
    ]:
        assert (r[v][mask] >= 0).all(), v
        assert (r[v][mask] <= pro_forma[mask] + tol).all(), v
    # The pro formas exist only in their own state.
    assert (r["federal_eitc_without_age_minimum"][~md] == 0).all()
    assert (r["me_pro_forma_childless_eitc"][~me] == 0).all()
    assert (r["nj_eitc"][~nj] == 0).all()

    # Entitlement, not only bounds. These households have no investment
    # income, separate return or dependency elsewhere, and every head and
    # spouse is at least 18. So a childless filer and spouse with SSNs and no
    # section 911 claim meet every qualification other than age that the
    # three states keep.
    ssn = np.array([h["ssn"] for h in households])
    assert (r["filer_meets_eitc_identification_requirements"] == ssn).all()
    qualified = childless & ssn & ~excludes
    # New Jersey pays such a filer who fails only the federal age test 40%
    # of the federal childless maximum whenever the federal credit
    # recomputed without the age test would be positive.
    nj_age_only = nj & qualified & ~federal_age & positive_table_credit & claims
    np.testing.assert_allclose(
        r["nj_eitc"][nj_age_only], nj_match * childless_maximum, atol=tol
    )
    # Maryland's pro forma is the whole recomputed federal credit for such a
    # filer when the filer or spouse is under the federal maximum age.
    under_maximum = np.array(
        [head_or_spouse_age_in(h, 0, federal_age_ceiling(year)) for h in households]
    )
    md_qualified = md & qualified & under_maximum
    np.testing.assert_allclose(
        r["federal_eitc_without_age_minimum"][md_qualified],
        pro_forma[md_qualified],
        atol=tol,
    )
    # Maine's pro forma is the whole recomputed federal credit for such a
    # filer aged 18 to 24 who fails the federal age test, and Maine pays its
    # childless rate on it (5219-S(5)-(6)).
    me_cohort = np.array([head_or_spouse_age_in(h, 18, 25) for h in households])
    me_qualified = (
        me & qualified & me_cohort & ~federal_age & r["eitc_marital_eligible"]
    )
    np.testing.assert_allclose(
        r["me_pro_forma_childless_eitc"][me_qualified],
        pro_forma[me_qualified],
        atol=tol,
    )
    np.testing.assert_allclose(
        r["me_eitc"][me_qualified],
        maine_childless_rate(year) * pro_forma[me_qualified],
        atol=tol,
    )
    return {"nj": nj_age_only, "md": md_qualified, "me": me_qualified}


def check(households, year=2025):
    r = calculate(households, year)
    entitled = assert_invariants(households, year, r)
    return r, entitled


GRID = [
    {
        "state": state,
        "head_age": head_age,
        "spouse_age": spouse_age,
        "child_ages": child_ages,
        "student": student,
        "wages": wages,
        "unemployment": unemployment,
        "exclusion": exclusion,
        "ssn": ssn,
        "takes_up": takes_up,
    }
    for state in STATES
    for head_age, spouse_age, student in (
        (20, None, False),
        (20, None, True),
        (24, None, True),
        (40, None, False),
        (70, None, False),
        (20, 30, False),
        (20, 21, False),
    )
    for child_ages in ([], [5])
    for wages, unemployment in (
        (0, 0),
        (1_000, 0),
        (1_000, 12_000),
        (8_000, 0),
        (30_000, 0),
    )
    for exclusion in (0, 30_000)
    for ssn, takes_up in ((True, True), (False, True), (True, False))
]


def test_grid_invariants():
    r, entitled = check(GRID)
    state = np.array([h["state"] for h in GRID])
    excludes = np.array([h["exclusion"] > 0 for h in GRID])
    # The grid reaches the cases each rule changes.
    twin = [GRID.index({**h, "exclusion": 0}) for h in GRID]
    for v in ["federal_eitc_without_age_minimum", "me_pro_forma_childless_eitc"]:
        # Section 911 claimants whose twin without the exclusion is paid.
        assert (excludes & (r[v][twin] > 0)).any(), v
    nj = state == "NJ"
    # New Jersey age-path payments, and federal payments where the phase-out
    # reduction exceeds the phase-in amount.
    assert (nj & r["nj_childless_eitc_age_eligible"] & (r["nj_eitc"] > 0)).any()
    assert (nj & (r["eitc"] > 0) & (r["eitc_reduction"] > r["eitc_phased_in"])).any()
    # Each state's entitlement check covers paid households.
    for s, mask in entitled.items():
        assert (mask & (r["eitc_phased_in"] > 0)).any(), s


def test_grid_invariants_2021():
    # In 2021 the federal childless minimum age was 19 (24 for students) and
    # there was no maximum (26 U.S.C. 32(n), as added by ARPA section 9621).
    r, entitled = check(GRID, 2021)
    # A full-time college student aged 20 fails the 2021 student minimum and takes
    # the age path in both New Jersey and Maine.
    assert (entitled["nj"] & (r["nj_eitc"] > 0)).any()
    assert (entitled["md"] & (r["federal_eitc_without_age_minimum"] > 0)).any()
    assert (entitled["me"] & (r["me_eitc"] > 0)).any()
