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


@pytest.mark.parametrize(
    "known",
    [
        {"tax_unit_role_input": "SPOUSE"},
        {"is_tax_unit_spouse": True},
        {"is_tax_unit_dependent": False},
    ],
)
def test_known_minor_spouse_leaves_another_minor_a_dependent(known):
    people = {
        "adult": {"age": 40, "is_tax_unit_dependent": False},
        "parent": {"age": 67, "is_tax_unit_dependent": True},
        "spouse": {"age": 17, **known},
        "child": {"age": 16},
    }
    situation = {
        "people": people,
        "tax_units": {"family": {"members": list(people), "filing_status": "JOINT"}},
    }
    result = complete_missing_tax_unit_roles(situation, "2025")
    assert result["people"]["child"]["is_tax_unit_dependent"] == {"2025": True}


@pytest.mark.parametrize(
    "minor, pairs, filled",
    [
        ({"age": 16}, None, True),
        ({"age": 17}, None, True),
        ({"is_child": True}, None, True),
        ({"monthly_age": {f"2025-{m:02}": 17 for m in range(1, 13)}}, None, True),
        ({"age": 16}, {"single": {"members": ["adult"]}}, True),
        ({"age": 17, "is_tax_unit_spouse": True}, None, False),
        ({"age": 17}, {"couple": {"members": ["adult", "minor"]}}, False),
    ],
)
def test_joint_return_with_a_dependent_adult_guesses_no_spouse(minor, pairs, filled):
    people = {
        "adult": {"age": 40, "is_tax_unit_dependent": False},
        "older": {"age": 19, "is_tax_unit_dependent": True},
        "minor": minor,
    }
    situation = {
        "people": people,
        "tax_units": {"family": {"members": list(people), "filing_status": "JOINT"}},
    }
    if pairs is not None:
        situation["marital_units"] = pairs
    result = complete_missing_tax_unit_roles(situation, "2025")["people"]["minor"]
    assert ("is_tax_unit_dependent" in result) is filled


def test_living_together_with_a_spouse_on_another_return_keeps_the_child():
    situation = {
        "people": {
            "adult": {"age": 32, "is_tax_unit_dependent": False},
            "child": {"age": 16},
            "spouse": {"age": 17, "is_tax_unit_head": True},
        },
        "tax_units": {
            "family": {"members": ["adult", "child"], "cohabitating_spouses": True},
            "other": {"members": ["spouse"]},
        },
        "households": {"home": {"members": ["adult", "child", "spouse"]}},
    }
    result = complete_missing_tax_unit_roles(situation, "2025")["people"]
    assert result["adult"]["is_tax_unit_head"] == {"2025": True}
    assert result["child"]["is_tax_unit_dependent"] == {"2025": True}


@pytest.mark.parametrize("age, filled", [(17, False), (18, True), (19, True)])
def test_prior_pay_still_identifies_lone_adults_after_wages_end(age, filled):
    situation = {
        "people": {
            "head": {"age": 41, "is_tax_unit_head": True},
            "spouse": {"age": 40, "is_tax_unit_spouse": True},
            "worker": {"age": age, "employment_income": {"2024": 1, "2025": 0}},
        },
        "tax_units": {
            "couple": {"members": ["head", "spouse"]},
            "single": {"members": ["worker"]},
        },
    }
    worker = complete_missing_tax_unit_roles(situation, "2025")["people"]["worker"]
    assert ("is_tax_unit_head" in worker) is filled


@pytest.mark.parametrize(
    "partner, status",
    [
        ({}, {}),
        ({"is_tax_unit_spouse": {"2024": True}}, {}),
        ({"is_tax_unit_spouse": True}, {}),
        ({"is_tax_unit_spouse": False}, {}),
        ({}, {"filing_status": "JOINT"}),
    ],
)
def test_living_together_never_leaves_a_return_without_its_filer(partner, status):
    situation = {
        "people": {
            "adult": {"age": 43},
            "minor": {"age": 17},
            "head": {"age": 42, "is_tax_unit_head": True},
            "partner": {"age": 41, "is_tax_unit_dependent": False, **partner},
        },
        "tax_units": {
            "family": {"members": ["adult", "minor"], "cohabitating_spouses": True},
            "couple": {"members": ["head", "partner"], **status},
        },
        "households": {
            "home": {"members": ["adult", "minor"]},
            "elsewhere": {"members": ["head", "partner"]},
        },
    }
    result = complete_missing_tax_unit_roles(situation, "2025")["people"]
    assert result["adult"]["is_tax_unit_head"] == {"2025": True}
    assert result["minor"]["is_tax_unit_dependent"] == {"2025": True}


@pytest.mark.parametrize(
    "status, other, filled",
    [
        ({"filing_status": "JOINT"}, {"age": 19, "is_tax_unit_dependent": True}, False),
        ({"filing_status": "JOINT"}, {"age": 38}, True),
        ({"filing_status": "SINGLE"}, {"age": 19, "is_tax_unit_dependent": True}, True),
        ({}, {"age": 19, "is_tax_unit_dependent": True}, True),
    ],
)
def test_ended_pay_counts_where_a_joint_filer_under_18_may_lack_an_entry(
    status, other, filled
):
    people = {
        "adult": {"age": 40, "is_tax_unit_dependent": False},
        "other": other,
        "minor": {"age": 17, "employment_income": {"2024": 300, "2025": 0}},
    }
    situation = {
        "people": people,
        "tax_units": {"family": {"members": list(people), **status}},
    }
    result = complete_missing_tax_unit_roles(situation, "2025")["people"]["minor"]
    assert ("is_tax_unit_dependent" in result) is filled


def test_declared_roles_fill_only_missing_flags_in_each_year():
    people = {
        name: {
            "tax_unit_role_input": {
                year: name.upper() for year in ("2024", "2025", "2026")
            }
        }
        for name in ("head", "spouse", "dependent")
    }
    people["head"]["is_tax_unit_head"] = {"2025": False}
    people.update(
        {
            "other": {"is_tax_unit_head": {"2025": True}},
            "partner": {"is_tax_unit_spouse": {"2024-03": True, "2025": True}},
            "child": {"is_tax_unit_dependent": {"2025": True}},
        }
    )
    units = {
        "family": {"members": ["head", "spouse", "dependent"]},
        "other": {"members": ["other", "partner", "child"]},
    }
    situation = {"people": people, "tax_units": units, "households": deepcopy(units)}
    original = deepcopy(situation)
    result = complete_missing_tax_unit_roles(situation)["people"]
    assert situation == original
    assert result["head"] == people["head"]
    assert result["spouse"] == {
        **people["spouse"],
        "is_tax_unit_spouse": {"2024": True, "2025": True},
    }
    assert result["dependent"] == {
        **people["dependent"],
        "is_tax_unit_dependent": {"2025": True},
    }
    assert result["partner"]["is_tax_unit_spouse"]["2024-03"] is True


@pytest.mark.parametrize("self_supported", [False, True])
def test_unspecified_roles_leave_ended_pay_and_december_birthday_unchanged(
    self_supported,
):
    people = {
        "parent": {
            "age": 40,
            "employment_income": 155000,
            "is_tax_unit_dependent": False,
        },
        "child": {"age": 16, "employment_income": {"2026": 12000, "2027": 0}},
        "birthday": {
            "monthly_age": {
                f"2027-{month:02}": 17 if month < 12 else 18 for month in range(1, 13)
            }
        },
    }
    if self_supported:
        people["child"]["is_tax_unit_dependent"] = False
    situation = {"people": people, "tax_units": {"family": {"members": list(people)}}}
    for unspecified in (False, True):
        if unspecified:
            for person in people.values():
                person["tax_unit_role_input"] = "UNSPECIFIED"
        result = complete_missing_tax_unit_roles(situation, "2027")["people"]
        assert result["child"]["is_tax_unit_dependent"] == (
            False if self_supported else {"2027": True}
        )
        assert "is_tax_unit_dependent" not in result["birthday"]


_SHARE = "share_of_care_and_support_costs_paid_by_tax_filer"


@pytest.mark.parametrize(
    "pair, status, second, teen, axis, expected",
    [
        ("second", None, {}, {}, False, True),
        ("second", "JOINT", {}, {}, False, True),
        ("second", None, {}, {"employment_income": {"2024": 1000}}, False, True),
        ("second", None, {}, {}, True, True),
        (None, None, {"is_tax_unit_spouse": True}, {}, False, True),
        (None, "JOINT", {}, {}, False, None),
        ("second", "HEAD_OF_HOUSEHOLD", {}, {}, False, None),
        ("second", None, {"is_tax_unit_dependent": True}, {}, False, None),
        ("teen", None, {}, {}, False, None),
        # The ages of 26 USC 152(c)(3) for a child with pay.
        ("second", None, {}, {"age": 18}, False, True),
        ("second", None, {}, {"age": 19}, False, None),
        ("second", None, {}, {"age": 23, "is_full_time_student": True}, False, True),
        ("second", None, {}, {"age": 24, "is_full_time_student": True}, False, None),
        # A grown person younger than a spouse needs less pay than the couple.
        ("second", None, {"employment_income": 1000}, {"age": 30}, False, None),
        ("second", None, {"employment_income": 1000.01}, {"age": 30}, False, True),
        (
            "second",
            None,
            {"employment_income_before_lsr": {"2024": 1000.01}},
            {"age": 30},
            False,
            True,
        ),
        ("second", None, {"employment_income": "many"}, {"age": 30}, False, None),
        ("second", None, {"employment_income": 9000}, {"age": 44}, False, True),
        ("second", None, {"employment_income": 9000}, {"age": 45}, False, None),
        ("second", None, {"employment_income": 9000}, {"age": 30}, True, None),
        (
            None,
            None,
            {"is_tax_unit_spouse": True, "employment_income": 9000},
            {"age": 30},
            False,
            True,
        ),
        # A loss isn't pay, and it can't show that the couple supports anybody.
        (
            "second",
            None,
            {},
            {"age": 30, "employment_income": 0, "self_employment_income": -5000},
            False,
            None,
        ),
        # Without pay, an older person may support a couple without pay.
        (
            "second",
            None,
            {"employment_income": 9000},
            {"age": 70, "employment_income": 0},
            False,
            True,
        ),
        ("second", None, {}, {"age": 70, "employment_income": 0}, False, None),
        ("second", None, {}, {"age": 44, "employment_income": 0}, False, True),
        (None, "JOINT", {}, {"age": 70, "employment_income": 0}, False, None),
        (
            "second",
            None,
            {},
            {"claimed_as_dependent_on_another_return": True},
            False,
            None,
        ),
        ("second", None, {}, {_SHARE: 0.5}, False, None),
        ("second", None, {}, {_SHARE: 0.51}, False, True),
        ("second", None, {"is_parent_of_filer_or_spouse": True}, {}, False, None),
        ("second", None, {"is_grandparent_of_filer_or_spouse": True}, {}, False, None),
        ("second", None, {}, {"is_related_to_head_or_spouse": False}, False, None),
        ("second", None, {}, {"is_tax_unit_dependent": False}, False, False),
        (None, None, None, {}, False, None),
    ],
)
def test_working_teen_with_two_identified_filers(
    pair, status, second, teen, axis, expected
):
    people = {"first": {"age": 45}}
    if second is not None:
        people["second"] = {"age": 43, **second}
        if second.get("is_tax_unit_spouse"):
            people["first"]["is_tax_unit_head"] = True
    people["teen"] = {"age": 17, "employment_income": 1000, **teen}
    people["younger"] = {"age": 8, "is_tax_unit_dependent": True}
    unit = {"members": list(people)}
    situation = {"people": people, "tax_units": {"family": unit}}
    if status:
        unit["filing_status"] = status
    if pair or second is None:
        spouses = ["first", pair] if pair else []
        marriages = {
            name: {"members": [name]} for name in people if name not in spouses
        }
        if spouses:
            marriages["couple"] = {"members": spouses}
        situation["marital_units"] = marriages
    if axis:
        situation["axes"] = [
            [
                {
                    "name": "employment_income",
                    "period": "2025",
                    "index": 2,
                    "min": 0,
                    "max": 5000,
                    "count": 2,
                }
            ]
        ]
    result = complete_missing_tax_unit_roles(situation, "2025")["people"]["teen"]
    if expected is None:
        assert "is_tax_unit_dependent" not in result
    elif expected:
        assert result["is_tax_unit_dependent"] == {"2025": True}
    else:
        assert result["is_tax_unit_dependent"] is False


@pytest.mark.parametrize("listed", [False, True])
def test_adult_without_pay_needs_a_listed_tax_unit(listed):
    people = {
        "first": {"age": 45, "employment_income": 50000},
        "second": {"age": 43},
        "older": {"age": 70},
        "younger": {"age": 8, "is_tax_unit_dependent": True},
    }
    situation = {
        "people": people,
        "marital_units": {
            "couple": {"members": ["first", "second"]},
            "older": {"members": ["older"]},
            "younger": {"members": ["younger"]},
        },
    }
    if listed:
        situation["tax_units"] = {"family": {"members": list(people)}}
    result = complete_missing_tax_unit_roles(situation, "2025")["people"]["older"]
    assert ("is_tax_unit_dependent" in result) is listed


@pytest.mark.parametrize("other", [None, "first", "last"])
@pytest.mark.parametrize(
    "income, dependent",
    [
        ({}, True),
        ({"taxable_private_pension_income": 96_000}, False),
        ({"taxable_interest_income": 1}, False),
        ({"social_security_retirement": 12_000}, True),
        ({"ssi_reported": 12_000}, True),
    ],
)
def test_older_parent_with_a_working_couple(other, income, dependent):
    people = {
        "earner": {"age": 45, "employment_income": 190_000},
        "spouse": {"age": 43},
        "parent": {"age": 71, **income},
    }
    marriages = {
        "couple": {"members": ["earner", "spouse"]},
        "parent": {"members": ["parent"]},
    }
    # Trigger completion either on this return or only on the unrelated one.
    if other is None:
        people["child"] = {"age": 8, "is_tax_unit_dependent": True}
        marriages["child"] = {"members": ["child"]}
    units = {"family": {"members": list(people)}}
    if other:
        people["other"] = {"age": 50, "is_tax_unit_dependent": False}
        marriages["other"] = {"members": ["other"]}
        units["other"] = {"members": ["other"]}
        if other == "first":
            people = {"other": people["other"], **people}
            marriages = {"other": marriages["other"], **marriages}
            units = {"other": units["other"], **units}
    situation = {
        "people": people,
        "marital_units": marriages,
        "tax_units": units,
        "households": deepcopy(units),
    }
    result = complete_missing_tax_unit_roles(situation, "2026")["people"]
    if dependent:
        assert result["parent"]["is_tax_unit_dependent"] == {"2026": True}
    else:
        assert "is_tax_unit_dependent" not in result["parent"]
    if other:
        assert result["other"]["is_tax_unit_dependent"] is False


@pytest.mark.parametrize(
    "age, interest, dependent",
    [
        (44, 0.01, True),
        (45, 0.01, False),
        (46, 0.01, False),
        (46, 0, True),
        (46, -0.01, True),
    ],
)
def test_other_income_at_the_older_spouses_age(age, interest, dependent):
    people = {
        "first": {"age": 45, "employment_income": 190_000, "is_tax_unit_head": True},
        "second": {"age": 43, "is_tax_unit_spouse": True},
        "relative": {"age": age, "taxable_interest_income": interest},
        "child": {"age": 8, "is_tax_unit_dependent": True},
    }
    situation = {"people": people, "tax_units": {"family": {"members": list(people)}}}
    result = complete_missing_tax_unit_roles(situation, "2026")["people"]["relative"]
    assert ("is_tax_unit_dependent" in result) is dependent
