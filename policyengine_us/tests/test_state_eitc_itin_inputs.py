"""Core input isolation for Md. Tax-Gen. 10-704 and 36 M.R.S. 5219-S.

Compare single returns with batches and vary one person's input across years.
The state worksheets must leave the federal calculation in place.
"""

import numpy as np
import pytest

from policyengine_us import Simulation
from test_state_eitc_itin import build_situation, merge_years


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
        if h["child_ids"]:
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
