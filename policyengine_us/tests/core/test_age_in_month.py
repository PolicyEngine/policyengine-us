"""A monthly age given for one person leaves everyone else at their yearly age."""

import json
import re
from pathlib import Path

import pandas as pd
import pytest
import yaml
from policyengine_core.periods import period

import policyengine_us
from policyengine_us import Simulation
from policyengine_us.tools.ltss_inputs import monthly_age_entered_in_month
from policyengine_us.tools.social_security_inputs import (
    export_source_inputs,
    reload_source_inputs,
)

MONTH = "2026-10"
MARKER = "medicaid_ltss_monthly_age_explicit_marker"
SNAP_CHILD = "has_snap_abawd_household_child"


def simulate(people, axes=None, state="MD"):
    members = list(people)
    situation = {
        "people": people,
        "tax_units": {"tax_unit": {"members": members}},
        "spm_units": {"spm_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "households": {
            "household": {"members": members, "state_code": {"2026": state}}
        },
    }
    if axes:
        situation["axes"] = axes
    return Simulation(situation=situation)


@pytest.fixture
def maryland_adults():
    return simulate(
        {
            "older": {"age": {"2026": 60}},
            "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        }
    )


def test_an_adult_without_a_monthly_age_is_not_a_newborn(maryland_adults):
    assert maryland_adults.calculate("age_in_month", MONTH).tolist() == [60, 30]
    # Nobody is a child, so neither adult is exempt from the SNAP time limit
    # for living with one.
    child_present = maryland_adults.calculate(SNAP_CHILD, MONTH)
    assert child_present.tolist() == [False, False]


@pytest.mark.parametrize(
    "older, younger, month, expected",
    [
        ({"age": {"2026": 60}}, {"age": {"2026": 30}}, MONTH, [60, 30]),
        # Other months use the yearly ages.
        (
            {"age": {"2026": 60}},
            {"age": {"2026": 30}, "monthly_age": {MONTH: 29}},
            "2026-09",
            [60, 30],
        ),
        # Each person keeps the months they enter.
        (
            {"age": {"2026": 60}, "monthly_age": {"2026-09": 59}},
            {"age": {"2026": 30}, "monthly_age": {MONTH: 29}},
            MONTH,
            [60, 29],
        ),
        # An age can be an arithmetic expression, and a month can drop its 0.
        (
            {"age": {"2026": "59 + 1"}},
            {"age": {"2026": 30}, "monthly_age": {"2026-1": 29}},
            "2026-01",
            [60, 29],
        ),
    ],
    ids=["no monthly ages", "another month", "different months", "expression"],
)
def test_the_age_used(older, younger, month, expected):
    simulation = simulate({"older": older, "younger": younger})
    assert simulation.calculate("age_in_month", month).tolist() == expected


@pytest.mark.parametrize("january", ["2026-1", "month:2026-01", "2026-01-01"])
@pytest.mark.parametrize("older_first", [True, False])
def test_both_people_keep_their_january_age(january, older_first):
    people = {
        "older": {"monthly_age": {"2026-01": 60}},
        "younger": {"monthly_age": {january: 30}},
    }
    if not older_first:
        people = dict(reversed(people.items()))
    ages = simulate(people).calculate("age_in_month", "2026-01")
    assert ages.tolist() == ([60, 30] if older_first else [30, 60])


def test_who_entered_an_age_for_the_month_itself():
    simulation = simulate(
        {
            "july": {"monthly_age": {"2025-07": 1}},
            "august": {"monthly_age": {"2025-08": 0}},
            "all_of_2026": {"monthly_age": {"2026": 12}},
        }
    )
    expected = {
        "2025-06": [False, False, False],
        "2025-07": [True, False, False],
        "2025-08": [False, True, False],
        "2025-09": [False, False, False],
        "2026-05": [False, False, True],
        "2027-01": [False, False, False],
    }
    person = simulation.populations["person"]
    # Read each month twice, because the first read stores the marker Core
    # carries into months without an entry.
    for month, entered in [*expected.items(), *expected.items()]:
        result = monthly_age_entered_in_month(person, period(month))
        assert result.tolist() == entered, month
    # Rules that read the marker itself still get the carried value.
    assert simulation.calculate(MARKER, "2025-09").tolist() == [False, True, False]


def test_a_newborns_monthly_age_of_zero_stays():
    simulation = simulate({"parent": {}, "newborn": {"monthly_age": {MONTH: 0}}})
    # Neither gives a yearly age, so both have the model's default of 40.
    assert simulation.calculate("age", 2026).tolist() == [40, 40]
    assert simulation.calculate("age_in_month", MONTH).tolist() == [40, 0]


def test_a_swept_yearly_age():
    axis = {"name": "age", "period": "2026", "min": 20, "max": 60, "count": 3}
    simulation = simulate(
        {"swept": {}, "other": {"monthly_age": {MONTH: 30}}}, [[axis]]
    )
    ages = simulation.calculate("age_in_month", MONTH).tolist()
    assert ages == [20, 30, 40, 30, 60, 30]


def test_a_swept_monthly_age():
    axis = {"name": "monthly_age", "period": MONTH, "min": 0, "max": 2, "count": 3}
    people = {"swept": {"age": {"2026": 1}}, "other": {"age": {"2026": 35}}}
    ages = simulate(people, [[axis]]).calculate("age_in_month", MONTH).tolist()
    assert ages == [0, 35, 1, 35, 2, 35]


def test_changing_an_age_later(maryland_adults):
    simulation = maryland_adults
    assert simulation.calculate("age_in_month", MONTH).tolist() == [60, 30]
    assert simulation.calculate(SNAP_CHILD, MONTH).tolist() == [False, False]
    simulation.get_holder("age").set_input("2026", [13, 30])
    assert simulation.calculate("age_in_month", MONTH).tolist() == [13, 30]
    assert simulation.calculate(SNAP_CHILD, MONTH).tolist() == [True, True]
    simulation.get_holder("monthly_age").set_input(MONTH, [62, 32])
    assert simulation.calculate(SNAP_CHILD, MONTH).tolist() == [False, False]
    assert simulation.calculate("age_in_month", MONTH).tolist() == [62, 32]


def test_changing_a_yearly_age_keeps_a_monthly_override(maryland_adults):
    simulation = maryland_adults
    assert simulation.calculate("age_in_month", MONTH).tolist() == [60, 30]
    simulation.get_holder("age").set_input("2026", [61, 31])
    # The younger person's monthly age was entered, so it stays.
    assert simulation.calculate("age_in_month", MONTH).tolist() == [61, 30]


@pytest.mark.parametrize("sort_keys", [False, True])
def test_saved_inputs_keep_who_entered_an_age(sort_keys):
    people = {
        "older": {"age": {"2026": 60}},
        "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        "newborn": {"age": {"2026": 1}, "monthly_age": {MONTH: 0}},
    }
    saved = export_source_inputs(simulate(people))
    reloaded = reload_source_inputs(json.loads(json.dumps(saved, sort_keys=sort_keys)))
    assert reloaded.calculate("age_in_month", MONTH).tolist() == [60, 30, 0]


def test_snapshot_with_an_added_person_is_refused(maryland_adults):
    saved = export_source_inputs(maryland_adults)
    saved["sources"]["people"]["added"] = {"age": {"2026": 5}}
    with pytest.raises(ValueError, match="differ from those it was exported with"):
        reload_source_inputs(saved)


@pytest.mark.parametrize("legacy", [False, True])
def test_sorted_snapshot_keeps_the_adults_ages(maryland_adults, legacy):
    saved = export_source_inputs(maryland_adults)
    if legacy:
        # Earlier version-1 snapshots stored the marker with each person's inputs.
        saved.pop("entity_order", None)
        saved["overrides"].pop(MARKER)
        saved["sources"]["people"]["older"][MARKER] = {MONTH: False}
        saved["sources"]["people"]["younger"][MARKER] = {MONTH: True}
    reloaded = reload_source_inputs(json.loads(json.dumps(saved, sort_keys=True)))
    assert reloaded.calculate("age_in_month", MONTH).tolist() == [60, 30]
    assert reloaded.calculate(SNAP_CHILD, MONTH).tolist() == [False, False]


@pytest.mark.parametrize("marker_first", [False, True])
def test_dataset_column_order_keeps_the_adults_ages(marker_first):
    columns = {
        "person_id": [1, 2],
        "age__2026": [60, 30],
        "state_code__2026": ["MD", "MD"],
    }
    for entity in ("household", "tax_unit", "spm_unit", "family", "marital_unit"):
        columns[f"person_{entity}_id"] = columns[f"{entity}_id"] = [1, 1]
    columns[f"{MARKER}__{MONTH}"] = [False, True]
    columns[f"monthly_age__{MONTH}"] = [0, 30]
    if not marker_first:
        columns = dict(reversed(columns.items()))
    simulation = Simulation(dataset=pd.DataFrame(columns))
    assert simulation.calculate("age_in_month", MONTH).tolist() == [60, 30]
    assert simulation.calculate(SNAP_CHILD, MONTH).tolist() == [False, False]


def test_saved_inputs_keep_arizona_medicaid_pathways():
    # Reuse the July IMD transfer case, including its independent expected pathways.
    path = (
        Path(policyengine_us.__file__).parent
        / "tests/policy/baseline/gov/hhs/medicaid/eligibility/long_term_care"
        / "financial/medicaid_ltss_financial_pathway.yaml"
    )
    case = next(
        case
        for case in yaml.safe_load(path.read_text())
        if "az_imd_21_explicit_ma_pass" in case["input"].get("people", {})
    )
    simulation = Simulation(
        situation=case["input"], default_input_period=case["period"]
    )
    pathway = "medicaid_ltss_financial_pathway"
    expected = case["output"][pathway]
    assert (
        simulation.calculate(pathway, case["period"]).decode_to_str().tolist()
        == expected
    )
    reloaded = reload_source_inputs(export_source_inputs(simulation))
    assert (
        reloaded.calculate(pathway, case["period"]).decode_to_str().tolist() == expected
    )


@pytest.mark.parametrize("infant_first", [True, False])
@pytest.mark.parametrize(
    "monthly, total",
    [({}, 12 * 30), ({"monthly_age": {"2026-01": 29}}, 29 + 11 * 30)],
    ids=["no monthly age", "a month"],
)
def test_one_persons_entry_for_the_whole_year(infant_first, monthly, total):
    # Massachusetts reads the months in an infant's year from this sum.
    people = {
        "infant": {"monthly_age": {"2026": 5}},
        "parent": {"age": {"2026": 30}, **monthly},
    }
    if not infant_first:
        people = dict(reversed(people.items()))
    ages = simulate(people).calculate("age_in_month", 2026).tolist()
    expected = [5, total]
    assert ages == pytest.approx(expected if infant_first else expected[::-1])


def test_georgia_tanf_does_not_count_an_adult_without_a_monthly_age_as_a_child():
    simulation = simulate(
        {
            "older": {"age": {"2026": 60}},
            "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        },
        state="GA",
    )
    eligible = simulation.calculate("ga_tanf_child_age_eligible", MONTH)
    assert eligible.tolist() == [False, False]


# Files that read monthly_age itself, with the number of reads. Each handles
# the zero that people without a monthly age read there.
DIRECT_MONTHLY_AGE_READS = {
    "household/demographic/age/age_in_month.py": 1,
    "gov/hhs/medicaid/eligibility/long_term_care/financial/"
    "medicaid_ltss_financial_pathway.py": 6,
    # Reads it only for the members whose age that December was entered.
    "gov/states/nc/ncdhhs/lieap/nc_lieap_income.py": 1,
    "gov/states/wa/dshs/tanf/eligibility/wa_tanf_income_eligible.py": 1,
}


def test_rules_read_age_in_month():
    # Once anyone has a monthly_age for a month, everyone without one reads 0
    # there, so a rule that reads monthly_age treats adults as newborns.
    root = Path(policyengine_us.__file__).parent / "variables"
    reads = {}
    for path in sorted(root.rglob("*.py")):
        count = len(re.findall(r"\(\s*[\"']monthly_age[\"']", path.read_text()))
        if count:
            reads[path.relative_to(root).as_posix()] = count
    assert reads == DIRECT_MONTHLY_AGE_READS


def test_should_invalidate_ltss_handles_none_simulation():
    from policyengine_us.tools.ltss_mn_inputs import _should_invalidate_ltss

    assert _should_invalidate_ltss("monthly_age") is False
    assert _should_invalidate_ltss("age") is False


def test_monthly_age_inputs_handles_fractional_totals_and_multimonth_periods():
    from policyengine_us.tools.ltss_inputs import _monthly_age_inputs

    # 12 * 0.1 == 1.2 suffers binary float drift (~1.11e-16) under subtraction.
    monthly = {f"2026-{m:02d}": 0.1 for m in range(1, 13)}
    monthly["2026"] = 1.2
    allocated = _monthly_age_inputs(monthly, "2026")
    assert len(allocated) == 12
    assert allocated["2026-01"] == pytest.approx(0.1)

    # A 3-month total expands before any sibling's 2026-01 input pads it,
    # and a covering yearly total only fills the remaining 9 months.
    quarter = _monthly_age_inputs(
        {"month:2026-01:3": 90, "2026": 360},
        "2026",
    )
    assert len(quarter) == 12
    assert quarter["2026-01"] == pytest.approx(30.0)
    assert quarter["2026-04"] == pytest.approx(30.0)


def test_dataset_marker_before_yearly_monthly_age_keeps_mask():
    columns = {
        "person_id": [1, 2],
        "household_id": [1, 1],
        "family_id": [1, 1],
        "tax_unit_id": [1, 1],
        "spm_unit_id": [1, 1],
        "marital_unit_id": [1, 1],
        "age__2026": [60, 30],
        "state_code__2026": ["MD", "MD"],
        f"{MARKER}__{MONTH}": [False, True],
        "monthly_age__2026": [0, 360],
    }
    simulation = Simulation(dataset=pd.DataFrame(columns))
    assert simulation.calculate("age_in_month", MONTH).tolist() == [60, 30]


@pytest.mark.parametrize("via_holder", [False, True])
def test_live_write_of_explicit_zero_replaces_missing_age(maryland_adults, via_holder):
    assert maryland_adults.calculate("age_in_month", MONTH).tolist() == [60, 30]
    if via_holder:
        maryland_adults.get_holder("monthly_age").set_input(MONTH, [0, 30])
    else:
        maryland_adults.set_input("monthly_age", MONTH, [0, 30])
    assert maryland_adults.calculate("age_in_month", MONTH).tolist() == [0, 30]
