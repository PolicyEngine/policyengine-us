"""New Mexico child income tax credit children and the 65+ medical exemption.

NMSA 7-2-18.34(J)(2) defines the child income tax credit's "qualifying child"
by IRC 152(c), which has no taxpayer identification number requirement, so
`nm_ctc_qualifying_children` counts 152(c) children whatever their Social
Security number status. NMSA 7-2-5.9(A) gives $3,000 to each filer or spouse 65 or
older who paid more than $28,000 of medical care expenses (the PIT-ADJ
instructions' "$28,000 or more" is not followed), with no pooling of spouses'
payments and no halving for married filing separately.

For households drawn by Hypothesis and a seeded population, in 2023-2026:

1. Reference count: `nm_ctc_qualifying_children` equals an independent count
   of the 152(c) tests the model records: a dependent who is the filer's
   child (not a parent or grandparent) and is either permanently and totally
   disabled, or younger than the older filer and under 19 or a full-time
   student under 24. Outside New Mexico it is 0.
2. Superset: where every dependent is younger than the older filer, it is
   never below the federal `eitc_child_count`, which adds the Social Security
   number requirement. (The federal helper does not apply the relative-age
   test of IRC 152(c)(3)(A), so the two counts are not ordered otherwise.)
3. Identification invariance: giving every dependent a Social Security
   number changes neither the count nor `nm_ctc`.
4. Label invariance: exchanging the head and spouse labels changes neither
   the count, `nm_ctc` nor `nm_medical_expense_exemption`.
5. Separate filing: a single adult filing separately gets half of `nm_ctc`
   (7-2-18.34(G)) and the whole `nm_medical_expense_exemption`.
6. Reference exemption: `nm_medical_expense_exemption` equals $3,000 for each
   filer (not a dependent) aged 65 or older whose own premiums, eligible
   long-term care premiums and other expenses, plus an equal share of the
   dependents' care, are more than $28,000 (NMSA 7-2-5.9(A)), if the return's
   expenses allow that many payments of $28,000.01. It is at least $3,000 if
   the own premiums of a filer aged 65 or older and an equal share of all the
   care are more than $28,000, as paid from community funds (IRS Publication
   555, PDF page 7), or if only one filer is 65 or older and can have paid more
   than $28,000 besides the other's own premiums, within the federal limits on
   long-term care premiums. So it never exceeds 2 x $3,000. The reference works in
   half-cents from the household's inputs. Under 7-2-5.9(B)(4)(d) the full
   qualified premium counts.
7. Moved payments: when some of one spouse's other expenses move to the other,
   who stays at or under $28,000, the exemption never rises.
8. Single filers: the exemption equals $3,000 when the filer is 65 or older
   and the federal subtotal plus its exclusion and premiums above the
   federal limit is, to the cent, more than $28,000.
9. Conservation: `nm_estimated_medical_expenses_paid` is each filer's
   reference payment, and 0 for dependents. Over the filers it adds up to the
   federal subtotal plus its exclusion, to that sum's float32 precision.
10. Payer facts: with a total supplied for the return, reports of what some
   spouses paid, or both, the exemption equals a reference that tries the
   total's unexplained balance on each filer in turn, and without a report
   also equal shares of the care, or all that the only filer aged 65 or older
   can have paid.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system

YEARS = [2023, 2024, 2025, 2026]
STATES = ["NM", "NM", "NM", "TX"]
SSN_CARD_TYPES = ["CITIZEN", "NON_CITIZEN_VALID_EAD", "OTHER_NON_CITIZEN", "NONE"]
RELATIONS = ["child", "child", "child", "parent", "grandparent"]
EXEMPTION = 3_000
MIN_EXPENSES = 28_000
TOLERANCE = 0.01
# Each drawn unit is computed five times: as drawn; with every dependent
# given a Social Security number; with the head and spouse labels exchanged;
# filing separately (a single adult only); and with some of one spouse's
# payments moved to the other (a couple only).
COPIES = DRAWN, CITIZEN, SWAPPED, SEPARATE, MOVED = range(5)


def money(high):
    return st.one_of(st.just(0), st.integers(1, high))


def _payments(total, premiums=0, long_term_care=0):
    """An adult's payments in cents, with `other` as the rest of the total."""
    return {
        "premiums": premiums,
        "long_term_care": long_term_care,
        "other": max(0, total - premiums - long_term_care),
    }


@st.composite
def payments(draw):
    total = draw(
        st.one_of(
            st.sampled_from([2_799_999, 2_800_000, 2_800_001]),
            st.integers(2_000_000, 3_200_000),
            money(6_000_000),
        )
    )
    # Long-term care premiums within the lowest age's limit stay whole, so
    # the total keeps its place next to the threshold.
    return _payments(total, draw(money(900_000)), draw(st.integers(0, 47_000)))


@st.composite
def adults(draw):
    return {
        "age": draw(st.one_of(st.integers(18, 90), st.sampled_from([64, 65, 66]))),
        "employment_income": draw(money(120_000)),
        "claimed_as_dependent_on_another_return": draw(st.booleans()),
        "payments": draw(payments()),
    }


@st.composite
def dependents(draw):
    relation = draw(st.sampled_from(RELATIONS))
    if relation == "child":
        age = draw(st.integers(0, 30))
    else:
        age = draw(st.integers(40, 95))
    return {
        "relation": relation,
        "age": age,
        "is_full_time_student": draw(st.booleans()) if 18 <= age <= 25 else False,
        "is_permanently_and_totally_disabled": draw(
            st.booleans() if relation == "child" else st.just(False)
        ),
        "ssn_card_type": draw(st.sampled_from(SSN_CARD_TYPES)),
        # The dependent's own premiums never count.
        "payments": {
            "premiums": draw(money(3_000_000)),
            "long_term_care": draw(money(700_000)),
            "other": draw(money(800_000)),
        },
    }


@st.composite
def units(draw):
    return {
        "state": draw(st.sampled_from(STATES)),
        "adults": draw(st.lists(adults(), min_size=1, max_size=2)),
        "dependents": draw(st.lists(dependents(), max_size=3)),
        "deduction": draw(money(20_000)),
        "moved_share": draw(st.floats(0, 1)),
    }


def _seeded_units(n, seed=20261009):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        drawn_adults = []
        for _ in range(int(rng.integers(1, 3))):
            drawn_adults.append(
                {
                    "age": int(rng.integers(18, 91)),
                    "employment_income": float(round(rng.uniform(0, 120_000))),
                    "claimed_as_dependent_on_another_return": bool(rng.random() < 0.2),
                    "payments": _payments(
                        [2_799_999, 2_800_000, 2_800_001][i % 3]
                        if i % 4 == 0
                        else int(rng.integers(0, 6_000_001)),
                        premiums=int(rng.integers(0, 900_001)),
                        long_term_care=int(rng.integers(0, 47_001)),
                    ),
                }
            )
        drawn_dependents = []
        for _ in range(int(rng.integers(0, 4))):
            relation = RELATIONS[int(rng.integers(len(RELATIONS)))]
            age = int(
                rng.integers(0, 31) if relation == "child" else rng.integers(40, 96)
            )
            drawn_dependents.append(
                {
                    "relation": relation,
                    "age": age,
                    "is_full_time_student": bool(
                        18 <= age <= 25 and rng.random() < 0.5
                    ),
                    "is_permanently_and_totally_disabled": bool(
                        relation == "child" and rng.random() < 0.1
                    ),
                    "ssn_card_type": SSN_CARD_TYPES[
                        int(rng.integers(len(SSN_CARD_TYPES)))
                    ],
                    "payments": {
                        "premiums": int(rng.integers(0, 3_000_001)),
                        "long_term_care": int(rng.integers(0, 700_001)),
                        "other": int(rng.integers(0, 800_001)) * (i % 2),
                    },
                }
            )
        out.append(
            {
                "state": STATES[i % len(STATES)],
                "adults": drawn_adults,
                "dependents": drawn_dependents,
                "deduction": int(rng.integers(0, 20_001)) * (i % 2),
                "moved_share": float(rng.random()),
            }
        )
    return out


def _crafted_units():
    """Edge cases the seeded draw rarely reaches."""

    def adult(age, income=20_000.0, paid=0):
        return {
            "age": age,
            "employment_income": income,
            "claimed_as_dependent_on_another_return": False,
            "payments": _payments(100 * paid),
        }

    def dependent(age, student=False, disabled=False, ssn="OTHER_NON_CITIZEN"):
        return {
            "relation": "child",
            "age": age,
            "is_full_time_student": student,
            "is_permanently_and_totally_disabled": disabled,
            "ssn_card_type": ssn,
            "payments": _payments(0),
        }

    def unit(adults, dependents):
        return {
            "state": "NM",
            "adults": adults,
            "dependents": dependents,
            "deduction": 0,
            "moved_share": 1.0,
        }

    elderly_parent = {**dependent(70, ssn="CITIZEN"), "relation": "parent"}
    return [
        # A student sibling older than, or as old as, the filer.
        unit([adult(20)], [dependent(22, student=True)]),
        unit([adult(20)], [dependent(20, student=True)]),
        # A disabled sibling older than the filer.
        unit([adult(20)], [dependent(30, disabled=True)]),
        # Younger than the older spouse only.
        unit([adult(25), adult(20)], [dependent(22, student=True)]),
        # The only 65+ person is a dependent parent.
        unit([adult(40, paid=30_000)], [elderly_parent]),
        # A 65+ filer with exactly $28,000 of expenses (not over $28,000).
        unit([adult(70, paid=28_000)], []),
        # Couples aged 65 or older: both, one and neither over $28,000.
        unit([adult(70, paid=30_000), adult(68, paid=28_001)], []),
        unit([adult(70, paid=30_000), adult(68, paid=5_000)], []),
        unit([adult(70, paid=15_000), adult(68, paid=15_000)], []),
        # Only the younger spouse's own care is over $28,000.
        unit([adult(66), adult(64, paid=40_000)], []),
        # The older spouse may have paid for the younger one's care.
        unit([adult(66), adult(60, paid=60_000)], []),
        unit([adult(60, paid=56_000), adult(66)], []),
        unit([adult(68), adult(60, paid=29_000)], []),
        unit([adult(60, paid=28_000), adult(68)], []),
    ]


def _eligible_long_term_care(person, year):
    """Long-term care premiums in cents up to the 26 U.S.C. 213(d)(10) limit."""
    limit = system.parameters(
        f"{year}-01-01"
    ).gov.irs.deductions.itemized.medical.long_term_care_premium_limit
    cap = 100 * int(limit.calc(np.array([person["age"]]), right=True)[0])
    return min(person["payments"]["long_term_care"], cap)


def _filer_payments(unit, year, *, federal=False):
    """Each adult's own payments in half-cents, with an equal share of the
    dependents' care. A dependent's own health insurance premiums don't count."""

    def premium(person):
        if federal:
            return _eligible_long_term_care(person, year)
        return person["payments"]["long_term_care"]

    care = sum(premium(d) + d["payments"]["other"] for d in unit["dependents"])
    return [
        2 * (a["payments"]["premiums"] + premium(a) + a["payments"]["other"])
        + 2 * care // len(unit["adults"])
        for a in unit["adults"]
    ]


def _moved(unit, year):
    """The unit with some of the first spouse's payments moved to the second,
    who stays at or under $28,000."""
    if len(unit["adults"]) == 1:
        return unit
    giver, receiver = unit["adults"]
    room = max(0, 2 * 100 * MIN_EXPENSES - _filer_payments(unit, year)[1]) // 2
    amount = min(int(unit["moved_share"] * giver["payments"]["other"]), room)

    def add(adult, change):
        paid = adult["payments"]
        return {**adult, "payments": {**paid, "other": paid["other"] + change}}

    return {**unit, "adults": [add(giver, -amount), add(receiver, amount)]}


def _payment_inputs(person):
    paid = person["payments"]
    return {
        "health_insurance_premiums": paid["premiums"] / 100,
        "long_term_health_insurance_premiums": paid["long_term_care"] / 100,
        "other_medical_expenses": paid["other"] / 100,
    }


def _situation(drawn_units, year):
    people, tax_units, households = {}, {}, {}
    for i, unit in enumerate(drawn_units):
        for copy in COPIES:
            members = []
            source = _moved(unit, year) if copy == MOVED else unit
            adult_list = list(source["adults"])
            if copy == SWAPPED:
                adult_list = adult_list[::-1]
            for j, adult in enumerate(adult_list):
                name = f"adult_{i}_{copy}_{j}"
                people[name] = {
                    "age": adult["age"],
                    "employment_income": adult["employment_income"],
                    "claimed_as_dependent_on_another_return": adult[
                        "claimed_as_dependent_on_another_return"
                    ],
                    "is_tax_unit_head": j == 0,
                    "is_tax_unit_spouse": j == 1,
                    "is_tax_unit_dependent": False,
                    "medicare_enrolled": False,
                    **_payment_inputs(adult),
                }
                members.append(name)
            for j, dependent in enumerate(unit["dependents"]):
                name = f"dependent_{i}_{copy}_{j}"
                people[name] = {
                    "age": dependent["age"],
                    "is_full_time_student": dependent["is_full_time_student"],
                    "is_permanently_and_totally_disabled": dependent[
                        "is_permanently_and_totally_disabled"
                    ],
                    "is_parent_of_filer_or_spouse": dependent["relation"] == "parent",
                    "is_grandparent_of_filer_or_spouse": dependent["relation"]
                    == "grandparent",
                    "ssn_card_type": (
                        "CITIZEN" if copy == CITIZEN else dependent["ssn_card_type"]
                    ),
                    "is_tax_unit_head": False,
                    "is_tax_unit_spouse": False,
                    "is_tax_unit_dependent": True,
                    "medicare_enrolled": False,
                    **_payment_inputs(dependent),
                }
                members.append(name)
            tax_unit = {
                "members": members,
                "self_employed_health_insurance_ald": {year: unit["deduction"]},
            }
            if len(unit["adults"]) == 2:
                tax_unit["filing_status"] = {year: "JOINT"}
            elif copy == SEPARATE:
                tax_unit["filing_status"] = {year: "SEPARATE"}
            tax_units[f"tax_unit_{i}_{copy}"] = tax_unit
            households[f"household_{i}_{copy}"] = {
                "members": members,
                "state_code": {year: unit["state"]},
            }
    people = {
        name: {k: {year: v} for k, v in values.items()}
        for name, values in people.items()
    }
    return {"people": people, "tax_units": tax_units, "households": households}


def _reference_children(unit):
    if unit["state"] != "NM":
        return 0
    oldest_filer = max(a["age"] for a in unit["adults"])
    return sum(
        d["relation"] == "child"
        and (
            d["is_permanently_and_totally_disabled"]
            or (
                d["age"] < oldest_filer
                and (d["age"] < 19 or (d["is_full_time_student"] and d["age"] < 24))
            )
        )
        for d in unit["dependents"]
    )


def _reference_payments(drawn_units, year):
    """`nm_estimated_medical_expenses_paid`, in the simulation's person order."""
    out = []
    for unit in drawn_units:
        for copy in COPIES:
            source = _moved(unit, year) if copy == MOVED else unit
            paid = _filer_payments(source, year, federal=True)
            if copy == SWAPPED:
                paid = paid[::-1]
            if unit["state"] != "NM":
                paid = [0] * len(paid)
            out += [amount / 200 for amount in paid] + [0] * len(unit["dependents"])
    return np.array(out, dtype=np.float32)


def _from_community_funds(unit, total):
    """1 if a filer aged 65 or older has over $28,000 of their own premiums and
    an equal share of the rest of the total, else 0. `total` is in half-cents."""
    limit = 2 * 100 * MIN_EXPENSES
    n = len(unit["adults"])
    premiums = [2 * adult["payments"]["premiums"] for adult in unit["adults"]]
    care = max(0, total - sum(premiums))
    return int(
        any(
            adult["age"] >= 65
            and n * own + care > n * limit
            # The other spouse's premiums cannot be paid by this filer as well.
            and total - (sum(premiums) - own) > limit
            for adult, own in zip(unit["adults"], premiums)
        )
    )


def _by_the_only_senior(unit, total, federal_total):
    """1 if just one filer is 65 or older, the return has over $28,000 within the
    federal limits, and over $28,000 is left without the other filer's own
    premiums, else 0. The totals are in half-cents."""
    limit = 2 * 100 * MIN_EXPENSES
    seniors = [adult["age"] >= 65 for adult in unit["adults"]]
    others = sum(
        2 * adult["payments"]["premiums"]
        for adult, senior in zip(unit["adults"], seniors)
        if not senior
    )
    return int(sum(seniors) == 1 and federal_total > limit and total - others > limit)


def _reference_exemption(unit, year):
    if unit["state"] != "NM":
        return 0
    # NMSA 7-2-5.9(A): "any individual sixty-five years of age or older" whose
    # own payments "exceed" $28,000.
    limit = 2 * 100 * MIN_EXPENSES
    own = _filer_payments(unit, year)
    count = sum(
        adult["age"] >= 65 and paid > limit for adult, paid in zip(unit["adults"], own)
    )
    federal = sum(_filer_payments(unit, year, federal=True))
    count = max(
        count,
        _from_community_funds(unit, sum(own)),
        _by_the_only_senior(unit, sum(own), federal),
    )
    # Shares in half a cent can put both spouses over $28,000 when no two
    # whole-cent payments could: each exemption needs $28,000.01.
    return EXEMPTION * min(count, sum(own) // (limit + 2))


def _reference_exemption_with_payer_facts(unit, year, subtotal, reports):
    """The exemption given the return's total in cents, or None, and each
    adult's reported payments in cents, or None. Works in half-cents."""
    limit = 2 * 100 * MIN_EXPENSES
    senior = [adult["age"] >= 65 for adult in unit["adults"]]
    own = _filer_payments(unit, year)
    total = sum(own) if subtotal is None else 2 * subtotal

    def count(amounts):
        return sum(old and paid > limit for old, paid in zip(senior, amounts))

    if any(report is not None for report in reports):
        rest = total - sum(2 * report for report in reports if report is not None)
        return EXEMPTION * count(
            [
                max(2 * adult["payments"]["premiums"], rest)
                if report is None
                else 2 * report
                for adult, report in zip(unit["adults"], reports)
            ]
        )
    balance = max(0, total - sum(own))
    best = max(
        # NMSA 7-2-5.9(A): a dollar of the other spouse's recorded premiums
        # cannot be paid by this filer as well.
        count(
            [
                min(
                    paid + balance * (i == j),
                    total
                    - 2
                    * sum(
                        adult["payments"]["premiums"]
                        for k, adult in enumerate(unit["adults"])
                        if k != i
                    ),
                )
                for i, paid in enumerate(own)
            ]
        )
        for j in range(len(own))
    )
    federal = total
    if subtotal is None:
        federal = sum(_filer_payments(unit, year, federal=True))
    best = max(
        best,
        _from_community_funds(unit, total),
        _by_the_only_senior(unit, total, federal),
    )
    # Each exemption needs its own expenses of at least $28,000.01.
    return EXEMPTION * min(best, total // (limit + 2))


def _describe(unit):
    return (
        f"{unit['state']} adults={[(a['age'], a['claimed_as_dependent_on_another_return'], a['payments']) for a in unit['adults']]} "
        f"dependents={[(d['relation'], d['age'], d['ssn_card_type'], d['payments']) for d in unit['dependents']]} "
        f"deduction={unit['deduction']} moved_share={unit['moved_share']}"
    )


def check_invariants(drawn_units, year):
    sim = Simulation(situation=_situation(drawn_units, year))

    def calc(name):
        return np.asarray(sim.calculate(name, year), dtype=float).reshape(
            -1, len(COPIES)
        )

    children = calc("nm_ctc_qualifying_children")
    eitc_children = calc("eitc_child_count")
    credit = calc("nm_ctc")
    exemption = calc("nm_medical_expense_exemption")
    gross = calc("itemized_medical_expenses") + calc(
        "itemized_medical_expenses_applied_exclusion"
    )
    paid = sim.calculate("nm_estimated_medical_expenses_paid", year)
    attributed = np.asarray(
        sim.map_result(paid, "person", "tax_unit"), dtype=float
    ).reshape(-1, len(COPIES))
    np.testing.assert_array_equal(paid, _reference_payments(drawn_units, year))
    for i, unit in enumerate(drawn_units):
        where = f"{year} unit {i}: {_describe(unit)}"
        single = len(unit["adults"]) == 1
        # 1. Reference count.
        assert children[i, DRAWN] == _reference_children(unit), where
        # 2. Superset of the EITC count where every dependent is younger than
        # the older filer (the New Mexico count is 0 elsewhere).
        oldest_filer = max(a["age"] for a in unit["adults"])
        if unit["state"] == "NM" and all(
            d["age"] < oldest_filer for d in unit["dependents"]
        ):
            assert children[i, DRAWN] >= eitc_children[i, DRAWN], where
        # 3. Identification invariance.
        assert children[i, CITIZEN] == children[i, DRAWN], where
        assert abs(credit[i, CITIZEN] - credit[i, DRAWN]) <= TOLERANCE, where
        # 4. Label invariance.
        assert children[i, SWAPPED] == children[i, DRAWN], where
        assert abs(credit[i, SWAPPED] - credit[i, DRAWN]) <= TOLERANCE, where
        assert abs(exemption[i, SWAPPED] - exemption[i, DRAWN]) <= TOLERANCE, where
        # 5. Separate filing.
        if single:
            assert abs(credit[i, SEPARATE] - credit[i, DRAWN] / 2) <= TOLERANCE, where
            assert abs(exemption[i, SEPARATE] - exemption[i, DRAWN]) <= TOLERANCE, where
        # 6. Reference exemption, at most one per filer.
        assert exemption[i, DRAWN] == _reference_exemption(unit, year), where
        assert 0 <= exemption[i, DRAWN] <= len(unit["adults"]) * EXEMPTION, where
        # 7. Moving payments to a spouse who stays at or under $28,000.
        assert exemption[i, MOVED] <= exemption[i, DRAWN], where
        assert exemption[i, MOVED] == _reference_exemption(_moved(unit, year), year), (
            where
        )
        # 8. Return-level rule for a single filer. The inputs are whole cents;
        # the federal sum can miss them by less than half a cent.
        if single and unit["state"] == "NM":
            for copy in (DRAWN, SEPARATE):
                # Section 7-2-5.9(B)(4)(d) restores the amount above the
                # age-based federal premium limit for each insured person.
                excess = sum(
                    person["payments"]["long_term_care"]
                    - _eligible_long_term_care(person, year)
                    for person in unit["adults"] + unit["dependents"]
                )
                over = round(gross[i, copy] * 100) + excess > MIN_EXPENSES * 100
                assert exemption[i, copy] == EXEMPTION * (
                    unit["adults"][0]["age"] >= 65 and over
                ), where
        # 9. Conservation. The federal amounts are float32 sums of up to
        # $200,000, so they can miss the exact cents.
        if unit["state"] == "NM":
            np.testing.assert_allclose(
                attributed[i], gross[i], rtol=0, atol=0.05, err_msg=where
            )
    return credit[:, DRAWN], exemption[:, DRAWN]


def _assert_coverage(drawn_units, credit, exemption, year):
    """The seeded population reaches the cases the invariants are about."""
    single = np.array([len(u["adults"]) == 1 for u in drawn_units])
    child_without_ssn = np.array(
        [
            any(
                d["relation"] == "child"
                and d["age"] < 19
                and d["ssn_card_type"] in ("OTHER_NON_CITIZEN", "NONE")
                for d in u["dependents"]
            )
            for u in drawn_units
        ]
    )
    elderly_dependent_only = np.array(
        [
            u["state"] == "NM"
            and all(a["age"] < 65 for a in u["adults"])
            and any(d["age"] >= 65 for d in u["dependents"])
            and max(_filer_payments(u, year)) > 2 * 100 * MIN_EXPENSES
            for u in drawn_units
        ]
    )
    not_younger_than_filers = np.array(
        [
            any(
                d["relation"] == "child"
                and not d["is_permanently_and_totally_disabled"]
                and d["age"] >= max(a["age"] for a in u["adults"])
                and (d["age"] < 19 or (d["is_full_time_student"] and d["age"] < 24))
                for d in u["dependents"]
            )
            for u in drawn_units
        ]
    )
    assert (child_without_ssn & (credit > 0)).any()
    assert not_younger_than_filers.any()
    assert (single & (credit > 0)).any()
    assert (single & (exemption > 0)).any()
    assert elderly_dependent_only.any()
    # Couples both 65 or older who together paid over $28,000 and get two
    # exemptions, one or none.
    pooled = np.array(
        [
            u["state"] == "NM"
            and len(u["adults"]) == 2
            and all(a["age"] >= 65 for a in u["adults"])
            and sum(_filer_payments(u, year)) > 2 * 100 * MIN_EXPENSES
            for u in drawn_units
        ]
    )
    assert set(exemption[pooled]) == {0, EXEMPTION, 2 * EXEMPTION}


@settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(st.sampled_from(YEARS), st.lists(units(), min_size=8, max_size=20))
def test_nm_ctc_children_and_medical_exemption_hypothesis(year, drawn_units):
    check_invariants(drawn_units, year)


@pytest.mark.parametrize("year", YEARS)
def test_nm_ctc_children_and_medical_exemption_seeded_population(year):
    drawn_units = _seeded_units(40) + _crafted_units()
    credit, exemption = check_invariants(drawn_units, year)
    _assert_coverage(drawn_units, credit, exemption, year)


@st.composite
def payer_facts(draw):
    unit = draw(units())
    amount = st.one_of(
        st.sampled_from([0, 2_799_999, 2_800_000, 2_800_001]), money(3_500_000)
    )
    # Float32 holds the cents of payments under $65,536, and of returns' totals
    # under $131,072.
    adults = [
        {**adult, "payments": _payments(draw(amount), draw(money(900_000)))}
        for adult in unit["adults"]
    ]
    dependents = [
        {**d, "payments": {**d["payments"], "other": d["payments"]["other"] // 4}}
        for d in unit["dependents"]
    ]
    unit = {**unit, "state": "NM", "adults": adults, "dependents": dependents}
    explained = sum(_filer_payments(unit, 2025)) // 2
    return {
        "unit": unit,
        # Often the amount that the inputs explain, or a little more.
        "subtotal": draw(
            st.one_of(
                st.just(explained),
                st.just(explained + 1),
                st.integers(explained, explained + 3_000_000),
                money(9_000_000),
            )
        ),
        "reports": [draw(st.one_of(st.none(), amount)) for _ in adults],
    }


@pytest.mark.parametrize(
    "with_subtotal, with_reports", [(True, False), (False, True), (True, True)]
)
@settings(
    max_examples=4,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(cases=st.lists(payer_facts(), min_size=10, max_size=20))
def test_nm_medical_exemption_payer_facts(with_subtotal, with_reports, cases):
    """10. Core records whether an input was supplied for a whole simulation, so
    each combination of facts runs in a simulation of its own."""
    year = 2025
    people, tax_units, households = {}, {}, {}
    expected = []
    for i, case in enumerate(cases):
        unit = case["unit"]
        subtotal = case["subtotal"] if with_subtotal else None
        reports = case["reports"] if with_reports else [None] * len(unit["adults"])
        members = []
        for j, person in enumerate(unit["adults"] + unit["dependents"]):
            filer = j < len(unit["adults"])
            name = f"person_{i}_{j}"
            members.append(name)
            people[name] = {
                "age": person["age"],
                "is_tax_unit_head": j == 0,
                "is_tax_unit_spouse": filer and j == 1,
                "is_tax_unit_dependent": not filer,
                "medicare_enrolled": False,
                **_payment_inputs(person),
            }
            if filer and reports[j] is not None:
                people[name]["nm_qualifying_medical_expenses_paid"] = reports[j] / 100
        tax_units[f"tax_unit_{i}"] = {"members": members}
        if with_subtotal:
            tax_units[f"tax_unit_{i}"]["itemized_medical_expenses"] = {
                year: subtotal / 100
            }
        households[f"household_{i}"] = {
            "members": members,
            "state_code": {year: "NM"},
        }
        expected.append(
            _reference_exemption_with_payer_facts(unit, year, subtotal, reports)
        )
    sim = Simulation(
        situation={
            "people": {
                name: {k: {year: v} for k, v in values.items()}
                for name, values in people.items()
            },
            "tax_units": tax_units,
            "households": households,
        }
    )
    np.testing.assert_array_equal(
        sim.calculate("nm_medical_expense_exemption", year), expected
    )
