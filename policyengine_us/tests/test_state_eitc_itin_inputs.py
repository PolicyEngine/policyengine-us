"""Core input isolation for Md. Tax-Gen. 10-704 and 36 M.R.S. 5219-S.

Compare single returns with batches and vary one person's input across years.
The state worksheets must leave the federal calculation in place.
"""

import numpy as np
import pytest

from policyengine_us import Simulation
from test_state_eitc_itin import FOREVER, build_situation, merge_years


def household(state, age, head_id="ITIN", children=(), files=True):
    return dict(
        state=state,
        head_age=age,
        head_id=head_id,
        spouse_id=None,
        child_ids=children,
        wages=10_000,
        exclusion=0,
        takes_up=True,
        files=files,
    )


def situation(households, year):
    built = build_situation(households, year)
    for i, h in enumerate(households):
        unit = built["tax_units"][f"tax_unit_{i}"]
        if h["state"] == "MD":
            built["households"][f"household_{i}"]["county_str"] = {
                year: "BALTIMORE_CITY_MD"
            }
        if h["spouse_id"]:
            unit["filing_status"] = {year: "JOINT"}
        elif h["child_ids"]:
            unit["filing_status"] = {year: "HEAD_OF_HOUSEHOLD"}
        for j in range(len(h["child_ids"])):
            built["people"][f"child_{i}_{j}"]["age"] = {year: 4 + 3 * j}
    return built


# At $10,000 the 2025 childless maximum is $649. A qualifying child
# gives 34% x $10,000, matched at 45% in Maryland and 25% in Maine.
@pytest.mark.parametrize(
    "claimant,year,federal,expected,late",
    [
        pytest.param(household("MD", 20, "SSN"), 2025, 0, 649, None, id="F"),
        pytest.param(household("ME", 20, "SSN"), 2025, 0, 324.50, None, id="G"),
        pytest.param(household("ME", 35, "ITIN", ["SSN"]), 2025, 0, 850, None, id="H"),
        pytest.param(
            household("MD", 35, "SSN", ["ITIN"]), 2025, 649, 1530, None, id="I"
        ),
        pytest.param(
            household("ME", 20, "SSN", files=False), 2025, None, 0, "head_0", id="D"
        ),
        pytest.param(
            household("ME", 35, "SSN", ["ITIN", "SSN", "NOTIN"]),
            2020,
            None,
            0,
            "child_0_1",
            id="Q",
        ),
        pytest.param(
            household("MD", 35, "ITIN", ["SSN"], files=False),
            2025,
            None,
            1530,
            None,
            id="E",
        ),
    ],
)
def test_state_credit_alone_and_with_supplied_neighbor(
    claimant, year, federal, expected, late
):
    state = claimant["state"]
    credit = state.lower() + "_eitc"
    neighbor = household(state, 35, "SSN", ["SSN"])
    # 10-704(c)(2) or 5219-S(1), (1-A) applied to a supplied $1,000.
    neighbor_credit = 450 if state == "MD" else (120 if year == 2020 else 250)

    def calculate(households):
        built = situation(households, year)
        for i, h in enumerate(households):
            unit = built["tax_units"][f"tax_unit_{i}"]
            if h is neighbor:
                unit["eitc"] = {year: 1_000}
            elif federal is not None:
                unit["eitc"] = {year: federal}
            elif year == 2020 and len(households) > 1:
                # Core fills an omitted federal input with zero. Keep Q's
                # actual one-child credit when its neighbor supplies eitc.
                unit["eitc"] = {year: 3_400}
            if not claimant["files"]:
                unit["tax_unit_is_filer"] = {year: h is neighbor}
            if h is claimant and late:
                person = built["people"][late]
                person["ssn_card_type"] = {year: "NON_CITIZEN_VALID_EAD"}
                person["me_eitc_tin_issued_by_due_date"] = {year: False}
        simulation = Simulation(situation=built)
        before = {
            name: np.array(simulation.calculate(name, year))
            for name in ("eitc", "eitc_child_count", "income_tax")
        }
        result = simulation.calculate(credit, year)
        for name, value in before.items():
            np.testing.assert_array_equal(simulation.calculate(name, year), value)
        return result

    alone = [calculate([h])[0] for h in (claimant, neighbor)]
    together = calculate([claimant, neighbor])
    np.testing.assert_allclose(together, alone, atol=0.01)
    np.testing.assert_allclose(alone, [expected, neighbor_credit], atol=0.01)


def test_filing_count_and_deadline_inputs_with_supplied_neighbor():
    """Check the state and local amounts alone and in a two-return simulation.

    Core stores inputs for a whole year vector. Give both returns their
    own filing fact and, when supplied, their own federal child count.
    """
    individual = {"gov.contrib.individual_eitc.in_effect": {FOREVER: True}}
    couple = dict(
        household("MD", 35, "SSN", ["SSN"], files=False),
        spouse_id="SSN",
        spouse_age=33,
        wages=14_000,
    )
    young = household("ME", 20, "SSN", files=False)
    neighbors = {}

    def check(
        claimant,
        expected,
        *,
        year=2025,
        filer=False,
        eitc=0,
        count=None,
        timely_ssn=None,
        reform=None,
    ):
        state = claimant["state"]
        neighbor = household(state, 35, "SSN", ["SSN"])
        credits = ("md_eitc", "md_local_eitc") if state == "MD" else ("me_eitc",)

        def calculate(households):
            built = situation(households, year)
            for i, h in enumerate(households):
                unit = built["tax_units"][f"tax_unit_{i}"]
                unit["tax_unit_is_filer"] = {year: h is neighbor or filer}
                if not h["child_ids"]:
                    unit["filing_status"] = {year: "SINGLE"}
                if h is neighbor or eitc is not None:
                    unit["eitc"] = {year: 1_000 if h is neighbor else eitc}
                if count is not None:
                    unit["eitc_child_count"] = {year: 1 if h is neighbor else count}
                if h is claimant and timely_ssn is not None:
                    head = built["people"][f"head_{i}"]
                    head["ssn_card_type"] = {year: "NON_CITIZEN_VALID_EAD"}
                    head["me_eitc_tin_issued_by_due_date"] = {year: True}
                    head["me_eitc_ssn_issued_by_due_date"] = {year: timely_ssn}
            sim = Simulation(situation=built, reform=reform)
            federal = {
                name: np.array(sim.calculate(name, year))
                for name in ("eitc", "eitc_child_count", "income_tax", "ctc")
            }
            values = np.column_stack([sim.calculate(v, year) for v in credits])
            for name, original in federal.items():
                np.testing.assert_array_equal(sim.calculate(name, year), original)
            return values

        key = state, year, count is not None, bool(reform)
        if key not in neighbors:
            neighbors[key] = calculate([neighbor])[0]
        alone = calculate([claimant])[0]
        together = calculate([claimant, neighbor])
        np.testing.assert_allclose(together, [alone, neighbors[key]], atol=0.01)
        np.testing.assert_allclose(alone, expected, atol=0.01)

    # 10-704(c)-(d), 5219-S(1-A), (7). The two-child maximum is $7,152.
    for state, expected in (("MD", [3218.40, 0]), ("ME", [1788])):
        parent = dict(household(state, 35, "SSN", ["SSN", "ITIN"]), wages=18_000)
        for count in (1, None):
            check(parent, expected, filer=True, eitc=4328, count=count)
    # 10-704(c)-(d) and IRC 32(d)(1). The couple needs a joint return.
    # 10-809(1) charges no county tax below the filing level ($15,750 single),
    # so only the $17,000 filer has a county credit: 32% x $160.93.
    check(household("MD", 30, "SSN"), [649, 0])
    check(dict(household("MD", 30, "SSN"), wages=17_000), [160.93, 51.50])
    check(dict(household("MD", 35, "SSN", ["SSN"]), wages=14_000), [1947.60, 0])
    check(couple, [0, 0], eitc=None)
    check(couple, [1947.60, 0], filer=True, eitc=None)
    # 5219-S(1), (5)-(7). Only the age expansion bypasses filing.
    for reform in (None, individual):
        check(household("ME", 35, "SSN"), [0], reform=reform)
    for timely in (False, True):
        check(young, [111.36 if timely else 0], year=2020, eitc=None, timely_ssn=timely)


def test_maine_filing_input_applies_to_the_whole_year_vector():
    # 5219-S(7). Core fills an omitted filing value with false when
    # another household supplies it. Only the first gets 50% x $649.
    filer = household("ME", 20, files=False)
    built = situation([filer, filer], 2025)
    built["tax_units"]["tax_unit_0"]["tax_unit_is_filer"] = {2025: True}
    simulation = Simulation(situation=built)
    np.testing.assert_array_equal(
        simulation.calculate("tax_unit_is_filer", 2025), [True, False]
    )
    np.testing.assert_allclose(
        simulation.calculate("me_eitc", 2025), [324.50, 0], atol=0.01
    )


def test_maine_number_deadline_is_specific_to_each_return():
    # 5219-S(7) applies to each year's deadline. Under (1) and (1-A)
    # the full credits are 20% x $1,502 in 2021 and 50% x $649 in 2025.
    households = [household("ME", 35), household("ME", 45)]
    timing = "me_eitc_tin_issued_by_due_date"
    results = []
    for supply_neighbor_date in (False, True):
        built = merge_years(situation(households, 2021), situation(households, 2025))
        built["people"]["head_0"][timing] = {2021: False}
        if supply_neighbor_date:
            built["people"]["head_1"][timing] = {2025: True}
        simulation = Simulation(situation=built)
        np.testing.assert_allclose(
            simulation.calculate("me_eitc", 2021), [0, 300.40], atol=0.01
        )
        results.append(simulation.calculate("me_eitc", 2025))
    np.testing.assert_allclose(results, [[324.50, 324.50]] * 2, atol=0.01)
