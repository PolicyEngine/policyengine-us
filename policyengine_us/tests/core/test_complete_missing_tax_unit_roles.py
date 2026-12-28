"""Year, axis and caller isolation contracts for partial role inputs."""

from copy import deepcopy

import pytest

from policyengine_us import Simulation
from policyengine_us.tools.tax_unit_roles import complete_missing_tax_unit_roles


def test_completion_is_local_to_each_year_and_preserves_the_caller():
    situation = {
        "people": {
            "parent": {"age": {"2024": 40, "2025": 41}},
            "sibling": {
                "age": {"2024": 8, "2025": 9},
                "is_tax_unit_dependent": {"2024": True, "2025": True},
            },
            "child": {"age": {"2024": 17, "2025": 18}},
        },
        "households": {
            "home": {
                "members": ["parent", "sibling", "child"],
                "state_code": {"2024": "NV", "2025": "NV"},
            }
        },
    }
    original = deepcopy(situation)
    sim = Simulation(situation=situation)
    assert situation == original
    assert sim.calculate("is_tax_unit_dependent", 2024).tolist() == [False, True, True]
    assert sim.calculate("is_tax_unit_dependent", 2025).tolist() == [False, True, False]


def test_income_axis_repeats_completed_null_and_age_axis_skips_completion():
    axis = {
        "name": "employment_income",
        "period": "2025",
        "index": 0,
        "min": 20000,
        "max": 60000,
        "count": 3,
    }
    situation = {
        "people": {
            "parent": {"age": {"2025": 40}},
            "older": {"age": {"2025": 8}, "is_tax_unit_dependent": {"2025": True}},
            "younger": {"age": {"2025": 6}, "is_tax_unit_dependent": {"2025": None}},
        },
        "households": {
            "home": {
                "members": ["parent", "older", "younger"],
                "state_code": {"2025": "NV"},
            }
        },
        "axes": [[axis]],
    }
    original = deepcopy(situation)
    sim = Simulation(situation=situation)
    assert situation == original
    assert sim.calculate("tax_unit_dependents", 2025).tolist() == [2, 2, 2]
    axis.update(name="age", index=2, min=17, max=19)
    assert complete_missing_tax_unit_roles(situation) is situation


@pytest.mark.parametrize(
    "last_month, expected", [(17, True), (18, False), (None, False)]
)
def test_monthly_age_requires_twelve_consistent_months(last_month, expected):
    months = {f"2025-{month:02}": 17 for month in range(1, 12)}
    months["2025-12"] = last_month
    situation = {
        "people": {
            "parent": {"is_tax_unit_dependent": False},
            "child": {"monthly_age": months},
        }
    }
    result = complete_missing_tax_unit_roles(situation, "2025")
    assert ("is_tax_unit_dependent" in result["people"]["child"]) is expected


def test_unlisted_adult_preserves_scalar_in_other_year_and_supplied_roles():
    situation = {
        "people": {
            "head": {"is_tax_unit_head": {"2025": True}},
            "other": {"is_tax_unit_head": False},
            "assigned": {"tax_unit_role_input": {"2024": "HEAD", "2025": "HEAD"}},
        },
        "tax_units": {"first": {"members": ["head"]}},
    }
    original = deepcopy(situation)
    result = complete_missing_tax_unit_roles(situation, "2024")
    assert situation == original
    assert result["people"]["other"]["is_tax_unit_head"] == {
        "2024": False,
        "2025": True,
    }
    assert result["people"]["assigned"] == situation["people"]["assigned"]


@pytest.mark.parametrize(
    "pay, index, filled",
    [
        ({}, 0, True),
        ({}, 2, False),
        ({"employment_income": {"2024": 500}}, 0, False),
        ({"employment_income": {"2026": 500}}, 0, True),
    ],
)
def test_swept_or_carried_pay_leaves_a_minor_to_the_caller(pay, index, filled):
    axis = {"name": "employment_income", "period": "2025", "index": index}
    situation = {
        "people": {
            "parent": {"age": {"2025": 40}},
            "older": {"age": {"2025": 8}, "is_tax_unit_dependent": {"2025": True}},
            "younger": {"age": {"2025": 16}, **pay},
        },
        "axes": [[{**axis, "min": 0, "max": 5000, "count": 2}]],
    }
    result = complete_missing_tax_unit_roles(situation, "2025")
    assert ("is_tax_unit_dependent" in result["people"]["younger"]) is filled


def test_pay_ends_by_kind_and_only_from_the_year_of_the_zero():
    situation = {
        "people": {
            "parent": {"is_tax_unit_dependent": {"2024": False, "2025": False}},
            "child": {"age": 16, "employment_income": {"2024": 300, "2025": 0}},
            "worker": {
                "age": 16,
                "employment_income": {"2024": 300, "2025": 0},
                "farm_operations_income": {"2024": -100},
            },
            "seasonal": {
                "age": 16,
                "employment_income": {"2025-01": 300, "2025-02": 0},
            },
        },
    }
    result = complete_missing_tax_unit_roles(situation)["people"]
    assert result["child"]["is_tax_unit_dependent"] == {"2025": True}
    assert "is_tax_unit_dependent" not in result["worker"]
    assert result["seasonal"]["is_tax_unit_dependent"] == {"2024": True}


def test_explicit_residence_and_support_defaults_preserve_completion():
    situation = {
        "people": {
            "parent": {"age": 40, "is_tax_unit_dependent": False},
            "child": {"age": 12},
        },
        "tax_units": {"family": {"members": ["parent", "child"]}},
    }
    defaults = deepcopy(situation)
    defaults["tax_units"]["family"]["cohabitating_spouses"] = False
    for person in defaults["people"].values():
        person.update(
            claimed_as_dependent_on_another_return=False,
            eitc_child_lived_with_taxpayer_more_than_half_year=True,
            is_related_to_head_or_spouse=True,
            lived_with_tax_filer_all_year=True,
            share_of_care_and_support_costs_paid_by_tax_filer=0,
            is_claimed_under_multiple_support_agreement=False,
        )
    for inputs in (situation, defaults):
        result = complete_missing_tax_unit_roles(inputs, "2025")
        assert result["people"]["child"]["is_tax_unit_dependent"] == {"2025": True}
