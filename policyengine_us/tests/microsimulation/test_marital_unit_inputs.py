"""Construction/data contracts that the policy YAML runner cannot assert.

Policy outcomes live in is_tax_unit_spouse.yaml and ssi_claim_is_joint.yaml.
These tests use one six-person dataset and small households to check
identifiers, year extension, caller isolation, clones and source-snapshot
round trips. The pairing tests call the preprocessing helper directly, with
the shared country system for the age-order fallback, without constructing
simulations.
"""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.system import system
from policyengine_us.tools.marital_units import infer_missing_marital_units
from policyengine_us.tools.social_security_inputs import (
    export_source_inputs,
    reload_source_inputs,
)


def _explicit_pair():
    return {
        "people": {
            "head": {"is_tax_unit_head": {"2024": True}},
            "spouse": {"is_tax_unit_spouse": {"2024": True}},
            "child": {"age": {"2024": 10}},
        },
        "tax_units": {"tax_unit": {"members": ["head", "spouse", "child"]}},
    }


def test_household_construction_does_not_mutate_input_and_expands_axes():
    situation = _explicit_pair()
    situation["axes"] = [
        [
            {
                "name": "employment_income",
                "period": "2024",
                "min": 0,
                "max": 10_000,
                "count": 2,
            }
        ]
    ]
    before = deepcopy(situation)
    sim = Simulation(situation=situation)
    assert situation == before
    assert sim.marital_unit.members_entity_id.tolist() == [0, 0, 1, 2, 2, 3]
    clone = sim.get_branch("copy")
    np.testing.assert_array_equal(
        clone.marital_unit.members_entity_id, sim.marital_unit.members_entity_id
    )


def test_dataset_marital_ids_survive_loading_and_year_extension():
    memberships = np.array([0, 17, 42, 42, 99, 99])
    tax_memberships = np.array([10, 10, 20, 20, 30, 40])
    person = pd.DataFrame(
        {
            "person_id": [101, 102, 201, 202, 301, 302],
            "age": [45, 18, 60, 40, 65, 63],
            "person_marital_unit_id": memberships,
            "person_tax_unit_id": tax_memberships,
            "person_household_id": [1] * 6,
            "person_family_id": [1] * 6,
            "person_spm_unit_id": [1] * 6,
        }
    )
    dataset = USSingleYearDataset(
        time_period=2024,
        person=person,
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0]}),
        family=pd.DataFrame({"family_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [10, 20, 30, 40]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [0, 17, 42, 99]}),
    )
    original_person = person.copy(deep=True)
    sim = Microsimulation(dataset=dataset, dataset_end_year=2025)
    np.testing.assert_array_equal(
        np.asarray(sim.marital_unit.ids)[sim.marital_unit.members_entity_id],
        memberships,
    )
    for year in (2024, 2025):
        np.testing.assert_array_equal(
            sim.calculate("person_marital_unit_id", year), memberships
        )
        np.testing.assert_array_equal(
            sim.calculate("is_tax_unit_spouse", year),
            [False, False, False, True, False, False],
        )
    pd.testing.assert_frame_equal(person, original_person)


@pytest.mark.parametrize(
    "marital_units",
    [
        {},
        {"reported": {"members": ["head", "child"]}},
    ],
)
def test_explicit_marital_mapping_is_left_untouched(marital_units):
    situation = _explicit_pair()
    situation["marital_units"] = marital_units
    original = deepcopy(situation)
    assert infer_missing_marital_units(situation) == original
    assert situation["marital_units"] is marital_units


def test_no_pairing_across_households_or_disjoint_role_periods():
    situation = _explicit_pair()
    situation["households"] = {
        "first": {"members": ["head", "child"]},
        "second": {"members": ["spouse"]},
    }
    inferred = infer_missing_marital_units(situation)
    assert all(len(unit["members"]) == 1 for unit in inferred["marital_units"].values())
    situation = _explicit_pair()
    situation["people"]["spouse"]["is_tax_unit_spouse"] = {"2025": True}
    inferred = infer_missing_marital_units(situation)
    assert all(len(unit["members"]) == 1 for unit in inferred["marital_units"].values())


@pytest.mark.parametrize(
    "extra_inputs",
    [
        {"is_tax_unit_spouse": {"2024": True, "2025": False}},
        {"is_tax_unit_head": {"2024": True}},
        {"is_tax_unit_dependent": {"2024": True}},
    ],
)
def test_ambiguous_or_changing_roles_give_everyone_their_own_unit(extra_inputs):
    # These computed on main, so the hook pairs no one rather than raising.
    situation = _explicit_pair()
    situation["people"]["spouse"].update(extra_inputs)
    assert _pairs(situation) == []


def test_separated_pair_and_partial_tax_units_stay_singletons():
    separated = _explicit_pair()
    separated["people"]["spouse"]["is_separated"] = {"2024": True}
    partial = _explicit_pair()
    partial["tax_units"]["tax_unit"]["members"] = ["head", "child"]
    for situation in (separated, partial):
        inferred = infer_missing_marital_units(situation)
        assert all(
            len(unit["members"]) == 1 for unit in inferred["marital_units"].values()
        )


def test_source_snapshot_round_trip_keeps_the_inferred_tax_spouse():
    # The snapshot writes the inferred marital units out as members, and the
    # reloaded simulation reads them as supplied; they agree with the tax
    # roles, so the second adult stays the tax spouse.
    sim = Simulation(situation={"people": {"first": {}, "second": {}}})
    reloaded = reload_source_inputs(export_source_inputs(sim))
    np.testing.assert_array_equal(
        reloaded.marital_unit.members_entity_id, sim.marital_unit.members_entity_id
    )
    assert sim.calculate("is_tax_unit_spouse", 2024).tolist() == [False, True]
    np.testing.assert_array_equal(
        reloaded.calculate("is_tax_unit_spouse", 2024),
        sim.calculate("is_tax_unit_spouse", 2024),
    )


def _married_family(**people):
    people = {
        "first": {"age": {"2024": 40}},
        "second": {"age": {"2024": 38}},
        "child": {"age": {"2024": 10}},
        **people,
    }
    return {
        "people": people,
        "tax_units": {"tax_unit": {"members": list(people)}},
        "families": {"family": {"members": list(people), "is_married": {"2024": True}}},
    }


def _pairs(situation):
    units = infer_missing_marital_units(situation)["marital_units"].values()
    return sorted(sorted(unit["members"]) for unit in units if len(unit["members"]) > 1)


def test_a_married_family_pairs_its_two_adults_but_not_its_children():
    assert _pairs(_married_family()) == [["first", "second"]]


@pytest.mark.parametrize(
    "people",
    [
        # A third adult leaves the married couple ambiguous.
        {"adult_child": {"age": {"2024": 21}}},
        {"second": {"age": {"2024": 38}, "is_separated": {"2024": True}}},
        {"second": {"age": {"2024": 38}, "is_tax_unit_dependent": {"2024": True}}},
    ],
)
def test_a_married_family_stays_unpaired_when_ambiguous(people):
    assert _pairs(_married_family(**people)) == []


def test_a_changing_is_married_input_pairs_no_one():
    situation = _married_family()
    situation["families"]["family"]["is_married"] = {"2024": True, "2025": False}
    assert _pairs(situation) == []


@pytest.mark.parametrize(
    "head, spouse",
    [
        ({"2024": np.True_}, {"2024": 1}),
        # Overlapping year and month inputs both apply to 2024.
        ({"2024": True}, {"2024-01": True}),
    ],
)
def test_true_role_inputs_pair_in_any_form_and_overlapping_period(head, spouse):
    situation = _explicit_pair()
    situation["people"]["head"]["is_tax_unit_head"] = head
    situation["people"]["spouse"]["is_tax_unit_spouse"] = spouse
    assert _pairs(situation) == [["head", "spouse"]]


def test_malformed_input_is_left_to_core_validation():
    bad_period = _explicit_pair()
    bad_period["people"]["head"]["is_tax_unit_head"] = {"not a period": True}
    listed_twice = _explicit_pair()
    listed_twice["tax_units"]["other"] = {"members": ["child"]}
    for situation in (bad_period, listed_twice):
        assert "marital_units" not in infer_missing_marital_units(situation)


def _fallback_pairs(people, **groups):
    situation = {
        "people": people,
        "tax_units": {"tax_unit": {"members": list(people)}},
        **groups,
    }
    units = infer_missing_marital_units(situation, "2024", system)["marital_units"]
    return sorted(
        sorted(unit["members"]) for unit in units.values() if len(unit["members"]) > 1
    )


@pytest.mark.parametrize(
    "people, pairs",
    [
        # The oldest adult and the next-oldest who fails the age test.
        (
            {"older": {"age": 45}, "younger": {"age": 20}, "child": {"age": 10}},
            [["older", "younger"]],
        ),
        # The qualifying child age test keeps an adult child out: under 19,
        ({"parent": {"age": 45}, "child": {"age": 18}}, []),
        # under 24 and a full-time student,
        (
            {
                "parent": {"age": 50},
                "child": {"age": 21, "is_full_time_college_student": True},
            },
            [],
        ),
        # in college or in secondary school,
        (
            {
                "parent": {"age": 50},
                "child": {"age": 21, "is_in_secondary_school": True},
            },
            [],
        ),
        # or permanently and totally disabled.
        (
            {
                "parent": {"age": 70},
                "child": {"age": 40, "is_permanently_and_totally_disabled": True},
            },
            [],
        ),
        # The role formulas take adults from is_child, which can be an input.
        ({"parent": {"age": 45}, "child": {"age": 30, "is_child": True}}, []),
        # A separated spouse leaves the unit without one, and no younger adult
        # takes their place (26 USC 7703(a)(2)).
        (
            {
                "first": {"age": 45},
                "second": {"age": 40, "is_separated": True},
                "third": {"age": 30},
            },
            [],
        ),
        # So does a separated head.
        ({"first": {"age": 45, "is_separated": True}, "second": {"age": 43}}, []),
        # Another member's separation doesn't stop the couple.
        (
            {
                "first": {"age": 45},
                "second": {"age": 43},
                "child": {"age": 18, "is_separated": True},
            },
            [["first", "second"]],
        ),
        # A pairing that changes between years pairs no one.
        ({"parent": {"age": 45}, "child": {"age": {"2024": 18, "2025": 19}}}, []),
    ],
)
def test_fallback_pairs_the_inferred_tax_head_and_spouse(people, pairs):
    assert _fallback_pairs(people) == pairs


@pytest.mark.parametrize(
    "roles, pairs",
    [
        # Supplied roles pair an 18-year-old spouse the age test would not.
        ({"first": "HEAD", "second": "SPOUSE"}, [["first", "second"]]),
        # And they keep a dependent adult out of a couple.
        ({"first": "HEAD", "second": "DEPENDENT"}, []),
    ],
)
def test_supplied_tax_roles_decide_the_couple(roles, pairs):
    people = {
        "first": {"age": 45, "tax_unit_role_input": roles["first"]},
        "second": {"age": 18 if roles["second"] == "SPOUSE" else 30},
    }
    people["second"]["tax_unit_role_input"] = roles["second"]
    assert _fallback_pairs(people) == pairs


@pytest.mark.parametrize(
    "second, groups, marked",
    [
        ({"age": 20}, {}, True),
        ({"age": 20, "is_tax_unit_spouse": True}, {}, False),
        ({"age": 20}, {"filing_status": "JOINT"}, False),
    ],
)
def test_only_a_couple_from_ages_alone_is_marked(second, groups, marked):
    # A formula can't see whether an entry named the couple, so the helper says so.
    people = {"first": {"age": 45}, "second": second, "child": {"age": 8}}
    tax_units = {"tax_unit": {"members": list(people), **groups}}
    situation = {"people": people, "tax_units": tax_units}
    units = infer_missing_marital_units(situation, "2024", system)["marital_units"]
    assert units["first"]["members"] == ["first", "second"]
    expected = {"2024": True} if marked else None
    assert units["first"].get("is_couple_inferred_from_ages") == expected
    assert "is_couple_inferred_from_ages" not in units["child"]


@pytest.mark.parametrize(
    "inputs, pairs",
    [
        # A true role input wins over tax_unit_role_input, as in the role
        # variables, so the dependent who is input as the head heads the couple,
        ({"other": {"is_tax_unit_head": True}}, [["other", "spouse"]]),
        # and one who is input as the spouse is the head's spouse.
        ({"other": {"is_tax_unit_spouse": True}}, [["head", "other"]]),
        # A false one takes the role away, and a head can't be the spouse.
        ({"head": {"is_tax_unit_head": False}}, []),
        ({"spouse": {"is_tax_unit_spouse": False}}, []),
        ({"spouse": {"is_tax_unit_head": True}}, []),
    ],
)
def test_role_inputs_win_over_supplied_tax_roles(inputs, pairs):
    people = {
        name: {"age": 45, "tax_unit_role_input": role, **inputs.get(name, {})}
        for name, role in (
            ("head", "HEAD"),
            ("spouse", "SPOUSE"),
            ("other", "DEPENDENT"),
        )
    }
    assert _fallback_pairs(people) == pairs
    # The role variables agree on who the head and spouse are.
    dated = {
        name: {variable: {"2024": value} for variable, value in person.items()}
        for name, person in people.items()
    }
    sim = Simulation(situation={"people": dated})
    roles = sim.calculate("is_tax_unit_head", 2024) | sim.calculate(
        "is_tax_unit_spouse", 2024
    )
    couple = sorted(name for name, holds in zip(people, roles) if holds)
    assert ([couple] if len(couple) == 2 else []) == pairs


def test_roles_missing_in_another_household_pair_no_one():
    # The role variables need a role for everyone in the tax unit, so a child
    # living elsewhere without one makes the unit's roles an error there.
    people = {
        "head": {"age": 45, "tax_unit_role_input": "HEAD"},
        "spouse": {"age": 45, "tax_unit_role_input": "SPOUSE"},
        "child": {"age": 10},
    }
    households = {
        "home": {"members": ["head", "spouse"]},
        "elsewhere": {"members": ["child"]},
    }
    assert _fallback_pairs(people, households=households) == []


def test_fallback_stops_at_a_false_is_married_or_another_household():
    adults = {"first": {"age": 45}, "second": {"age": 40}}
    unmarried = {"family": {"members": list(adults), "is_married": False}}
    assert _fallback_pairs(adults, families=unmarried) == []
    apart = {
        "one": {"members": ["first"]},
        "two": {"members": ["second"]},
    }
    assert _fallback_pairs(adults, households=apart) == []


@pytest.mark.parametrize(
    "order",
    [
        ["grandchild", "husband", "wife"],
        ["husband", "grandchild", "wife"],
    ],
)
def test_inputs_dated_after_the_default_input_year_keep_the_couple(order):
    # With a default input year of 2024, a payload dated 2026 must still pair
    # its couple wherever they are listed.
    people = {
        "grandchild": {"age": {"2026": 10}},
        "husband": {"age": {"2026": 70}},
        "wife": {"age": {"2026": 68}},
    }
    sim = Simulation(
        situation={"people": {name: people[name] for name in order}},
        default_input_period=2024,
    )
    units = sim.marital_unit.members_entity_id.tolist()
    index = {name: position for position, name in enumerate(order)}
    assert units[index["husband"]] == units[index["wife"]]
    assert units[index["grandchild"]] != units[index["husband"]]


def test_two_tax_units_each_pair_their_own_couple():
    people = {
        "first_head": {"age": 45},
        "first_spouse": {"age": 43},
        "second_head": {"age": 40},
        "second_spouse": {"age": 38},
        "child": {"age": 5},
    }
    situation = {
        "people": people,
        "tax_units": {
            "first": {"members": ["first_head", "first_spouse", "child"]},
            "second": {"members": ["second_head", "second_spouse"]},
        },
    }
    units = infer_missing_marital_units(situation, "2024", system)["marital_units"]
    pairs = sorted(
        sorted(unit["members"]) for unit in units.values() if len(unit["members"]) > 1
    )
    assert pairs == [["first_head", "first_spouse"], ["second_head", "second_spouse"]]


def test_two_couples_in_one_tax_unit_pair_only_the_role_couple():
    # A known limitation: the role formulas pick one head and one spouse.
    people = {
        "older_husband": {"age": 70},
        "older_wife": {"age": 68},
        "younger_husband": {"age": 45},
        "younger_wife": {"age": 43},
    }
    assert _fallback_pairs(people) == [["older_husband", "older_wife"]]


def test_integer_person_ids_pair():
    people = {1: {"age": 45}, 2: {"age": 43}, 3: {"age": 10}}
    assert _fallback_pairs(people) == [["1", "2"]]


def test_a_false_spouse_input_leaves_the_roles_without_a_couple():
    people = {"first": {"age": 45}, "second": {"age": 43, "is_tax_unit_spouse": False}}
    assert _fallback_pairs(people) == []


@pytest.mark.parametrize(
    "filing_status, pairs",
    [
        (None, []),
        # Only a married couple files jointly (26 USC 6013(a)).
        ("JOINT", [["head", "spouse"]]),
        # A status that changes between periods counts as no status, so the
        # age test applies, even when the last year's status is JOINT.
        ({"2024": "SINGLE", "2025": "JOINT"}, []),
    ],
)
def test_a_joint_return_pairs_a_spouse_the_age_test_would_not(filing_status, pairs):
    people = {
        "head": {"age": 22},
        "spouse": {"age": 20, "is_full_time_college_student": True},
    }
    tax_units = {"tax_unit": {"members": list(people)}}
    if filing_status is not None:
        tax_units["tax_unit"]["filing_status"] = filing_status
    assert _fallback_pairs(people, tax_units=tax_units) == pairs


@pytest.mark.parametrize(
    "households, pairs",
    [
        # Only married people file separately (26 USC 1(d)).
        ({"home": {"members": ["first", "second"]}}, [["first", "second"]]),
        # Three separate filers don't say who is married to whom.
        ({"home": {"members": ["first", "second", "third"]}}, []),
        # A marital unit is a married, co-habiting couple.
        ({"one": {"members": ["first"]}, "two": {"members": ["second"]}}, []),
    ],
)
def test_the_two_separate_filers_of_a_household_pair(households, pairs):
    names = [name for home in households.values() for name in home["members"]]
    people = {name: {"age": 45} for name in names}
    tax_units = {
        name: {"members": [name], "filing_status": "SEPARATE"} for name in names
    }
    assert _fallback_pairs(people, tax_units=tax_units, households=households) == pairs


@pytest.mark.parametrize(
    "roles, status",
    [
        # Explicit roles settle the couple whatever the status says.
        (
            {
                "husband": {"is_tax_unit_head": True},
                "wife": {"is_tax_unit_spouse": True},
            },
            {"2025": "JOINT", "2026": "SEPARATE"},
        ),
        # Without roles, step 4 pairs them as it would with no status.
        ({}, {"2025": "SINGLE", "2026": "HEAD_OF_HOUSEHOLD"}),
    ],
)
def test_a_changing_filing_status_counts_as_no_status(roles, status):
    people = {
        "husband": {"age": 70, **roles.get("husband", {})},
        "wife": {"age": 68, **roles.get("wife", {})},
    }
    tax_units = {"tax_unit": {"members": list(people), "filing_status": status}}
    assert _fallback_pairs(people, tax_units=tax_units) == [["husband", "wife"]]


def _separate_return_pairs(tax_units, people, **groups):
    # All in one household. Each tax unit files separately unless it gives
    # (members, filing_status).
    situation = {
        "people": people,
        "tax_units": {
            name: (
                {"members": unit[0], "filing_status": unit[1]}
                if isinstance(unit, tuple)
                else {"members": unit, "filing_status": "SEPARATE"}
            )
            for name, unit in tax_units.items()
        },
        "households": {"home": {"members": list(people)}},
        **groups,
    }
    units = infer_missing_marital_units(situation, "2024", system)["marital_units"]
    return sorted(
        sorted(unit["members"]) for unit in units.values() if len(unit["members"]) > 1
    )


@pytest.mark.parametrize(
    "tax_units, people, groups, pairs",
    [
        # A separate status that changes between periods counts as no status.
        (
            {
                "one": ["first"],
                "two": (["second"], {"2024": "SEPARATE", "2025": "SINGLE"}),
            },
            {"first": {"age": 45}, "second": {"age": 45}},
            {},
            [],
        ),
        # A separated filer pairs no one.
        (
            {"one": ["first"], "two": ["second"]},
            {"first": {"age": 45}, "second": {"age": 45, "is_separated": True}},
            {},
            [],
        ),
        # Nor does a family that says the two aren't married.
        (
            {"one": ["first"], "two": ["second"]},
            {"first": {"age": 45}, "second": {"age": 45}},
            {
                "families": {
                    "family": {"members": ["first", "second"], "is_married": False}
                }
            },
            [],
        ),
        # A separate return with no clear filer (two adults, neither a head
        # input nor a dependent) still counts, so three returns pair no one.
        (
            {"one": ["first"], "two": ["second"], "three": ["third", "fourth"]},
            {
                "first": {"age": 45},
                "second": {"age": 45},
                "third": {"age": 45},
                "fourth": {"age": 45, "is_tax_unit_spouse": False},
            },
            {},
            [],
        ),
        # A true is_tax_unit_head input names the filer of a two-adult unit.
        (
            {"one": ["first", "roommate"], "two": ["second"]},
            {
                "first": {"age": 45, "is_tax_unit_head": True},
                "roommate": {"age": 30, "is_tax_unit_spouse": False},
                "second": {"age": 45},
            },
            {},
            [["first", "second"]],
        ),
        # An adult input as a dependent isn't the filer.
        (
            {"one": ["first", "parent"], "two": ["second"]},
            {
                "first": {"age": 45},
                "parent": {"age": 70, "is_tax_unit_dependent": True},
                "second": {"age": 45},
            },
            {},
            [["first", "second"]],
        ),
        # Nor is a person input as a child, whatever their age.
        (
            {"one": ["first", "kid"], "two": ["second"]},
            {
                "first": {"age": 45},
                "kid": {"age": 30, "is_child": True},
                "second": {"age": 45},
            },
            {},
            [["first", "second"]],
        ),
        # A filer already in a couple from the earlier steps stays in it.
        (
            {"one": ["first", "partner"], "two": ["second"]},
            {
                "first": {"age": 45, "is_tax_unit_head": True},
                "partner": {"age": 43, "is_tax_unit_spouse": True},
                "second": {"age": 45},
            },
            {},
            [["first", "partner"]],
        ),
        # Entered roles name the filer beside an adult dependent child,
        (
            {"one": ["first", "child"], "two": ["second"]},
            {
                "first": {"age": 65, "tax_unit_role_input": "HEAD"},
                "child": {"age": 22, "tax_unit_role_input": "DEPENDENT"},
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {},
            [["first", "second"]],
        ),
        # or a dependent parent older than the filer,
        (
            {"one": ["parent", "first"], "two": ["second"]},
            {
                "parent": {"age": 88, "tax_unit_role_input": "DEPENDENT"},
                "first": {"age": 65, "tax_unit_role_input": "HEAD"},
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {},
            [["first", "second"]],
        ),
        # and the other return can have no role entered.
        (
            {"one": ["first", "child"], "two": ["second"]},
            {
                "first": {"age": 65, "tax_unit_role_input": "HEAD"},
                "child": {"age": 22, "tax_unit_role_input": "DEPENDENT"},
                "second": {"age": 65},
            },
            {},
            [["first", "second"]],
        ),
        # Entered roles can make a minor the filer.
        (
            {"one": ["first"], "two": ["second"]},
            {
                "first": {"age": 17, "tax_unit_role_input": "HEAD"},
                "second": {"age": 18},
            },
            {},
            [["first", "second"]],
        ),
        # Roles for only some of a return's members name no filer. The role
        # variables raise an error when they are calculated from such a set.
        (
            {"one": ["first", "child"], "two": ["second"]},
            {
                "first": {"age": 65, "tax_unit_role_input": "HEAD"},
                "child": {"age": 10},
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {},
            [],
        ),
        # So are roles without one HEAD.
        (
            {"one": ["first"], "two": ["second"]},
            {
                "first": {"age": 65, "tax_unit_role_input": "SPOUSE"},
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {},
            [],
        ),
        # A false is_tax_unit_head input takes the role from the entered head.
        (
            {"one": ["first"], "two": ["second"]},
            {
                "first": {
                    "age": 65,
                    "tax_unit_role_input": "HEAD",
                    "is_tax_unit_head": False,
                },
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {},
            [],
        ),
        # A head also input as a dependent isn't a clear filer, and neither is
        # the other adult, whose entered role is dependent.
        (
            {"one": ["first", "other"], "two": ["second"]},
            {
                "first": {
                    "age": 65,
                    "tax_unit_role_input": "HEAD",
                    "is_tax_unit_dependent": True,
                },
                "other": {"age": 65, "tax_unit_role_input": "DEPENDENT"},
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {},
            [],
        ),
        # A return whose roles name a spouse in another household doesn't pair
        # its head with someone else.
        (
            {"one": ["first", "away"], "two": ["second"]},
            {
                "first": {
                    "age": 65,
                    "tax_unit_role_input": "HEAD",
                    "is_tax_unit_head": True,
                },
                "away": {"age": 65, "tax_unit_role_input": "SPOUSE"},
                "second": {"age": 65, "tax_unit_role_input": "HEAD"},
            },
            {
                "households": {
                    "home": {"members": ["first", "second"]},
                    "elsewhere": {"members": ["away"]},
                }
            },
            [],
        ),
        (
            {"one": ["first"], "two": ["second"]},
            {"first": {"age": 45}, "second": {"age": 45}},
            {
                "families": {
                    "a": {"members": ["first"]},
                    "b": {"members": ["second"]},
                }
            },
            [],
        ),
        (
            {"one": ["first"], "two": ["second"]},
            {"first": {"age": 45}, "second": {"age": 45}},
            {"families": {"a": {"members": ["first", "second"]}}},
            [["first", "second"]],
        ),
        (
            {"one": ["first"], "two": ["second"]},
            {"first": {"age": 45}, "second": {"age": 45}},
            {"families": {"a": {"members": ["first"]}}},
            [["first", "second"]],
        ),
        (
            {"one": ["first"], "two": ["second"]},
            {"first": {"age": 45}, "second": {"age": 45}},
            {},
            [["first", "second"]],
        ),
    ],
)
def test_the_separate_filer_rules(tax_units, people, groups, pairs):
    assert _separate_return_pairs(tax_units, people, **groups) == pairs


@pytest.mark.parametrize(
    "first, second, paired",
    [
        # Either slot, in either direction, dated or not.
        ({"person_id": 1}, {"person_id": 2, "parent_1_id": 1}, False),
        ({"person_id": 1}, {"person_id": 2, "parent_2_id": 1}, False),
        ({"person_id": 1, "parent_1_id": 2}, {"person_id": 2}, False),
        (
            {"person_id": {"2024": 1}},
            {"person_id": {"2024": 2}, "parent_1_id": {"2024": 1}},
            False,
        ),
        # Without person ids, Core numbers people from 0 in order.
        ({"parent_1_id": 2}, {}, False),
        # Two people who name the same parent, an id of 0 or blank, or the id
        # of someone else.
        (
            {"person_id": 1, "parent_1_id": 9},
            {"person_id": 2, "parent_1_id": 9},
            True,
        ),
        ({"person_id": 1, "parent_1_id": 0}, {"parent_1_id": 0}, True),
        ({"person_id": 1}, {"person_id": 2, "parent_1_id": None}, True),
        ({"person_id": 1}, {"person_id": 2, "parent_1_id": 3}, True),
    ],
)
def test_a_parent_and_child_who_file_separately_do_not_pair(first, second, paired):
    people = {
        "first": {"age": 88, "tax_unit_role_input": "HEAD", **first},
        "dependent": {"age": 22, "tax_unit_role_input": "DEPENDENT"},
        "second": {"age": 65, "tax_unit_role_input": "HEAD", **second},
    }
    tax_units = {"one": ["first", "dependent"], "two": ["second"]}
    expected = [["first", "second"]] if paired else []
    assert _separate_return_pairs(tax_units, people) == expected


@pytest.mark.parametrize(
    "one, two, lived_apart",
    [
        # False is the default, and some callers enter every default, so a
        # false on one return or on both doesn't separate the couple.
        (False, False, None),
        (False, None, None),
        (None, {"2024": False}, None),
        ({"2024": None}, None, None),
        (True, None, None),
        # Beside a true for the same year it says nothing either.
        (0, 1, None),
        # Beside a true for another year it says that they lived apart then.
        ({"2024": True, "2025": False}, True, {"2024": False, "2025": True}),
    ],
)
def test_a_false_cohabitating_input_keeps_separate_filers_paired(one, two, lived_apart):
    situation = {
        "people": {"first": {"age": 65}, "second": {"age": 65}},
        "tax_units": {
            name: {
                "members": [member],
                "filing_status": "SEPARATE",
                "cohabitating_spouses": value,
            }
            for name, member, value in (("a", "first", one), ("b", "second", two))
        },
        "households": {"home": {"members": ["first", "second"]}},
    }
    units = infer_missing_marital_units(situation, "2024", system)["marital_units"]
    expected = {"members": ["first", "second"]}
    if lived_apart is not None:
        expected["marital_unit_lived_apart"] = lived_apart
    assert units == {"first": expected}


@pytest.mark.parametrize(
    "roles",
    [
        # Only some members have a role,
        {"first": "HEAD"},
        # or everyone does but no one is the HEAD.
        {"first": "SPOUSE", "child": "DEPENDENT"},
    ],
)
def test_only_a_head_input_names_the_filer_of_incomplete_roles(roles):
    # Without a head input the only adult isn't assumed to be the filer. With
    # one, the role variables don't use the entered roles for the head.
    tax_units = {"one": ["first", "child"], "two": ["second"]}
    people = {"first": {"age": 65}, "child": {"age": 10}, "second": {"age": 65}}
    for name, role in roles.items():
        people[name]["tax_unit_role_input"] = role
    assert _separate_return_pairs(tax_units, people) == []
    people["first"]["is_tax_unit_head"] = True
    people["second"]["is_tax_unit_head"] = True
    assert _separate_return_pairs(tax_units, people) == [["first", "second"]]


def test_numeric_roles_match_role_names():
    # Core reads a numeric enum input as a position in the enum.
    from policyengine_us.tools import marital_units

    tax_units = {"one": ["first", "child"], "two": ["second"]}

    def pairs(first, child, child_age, second):
        people = {
            "first": {"age": 65, "tax_unit_role_input": first},
            "child": {"age": child_age, "tax_unit_role_input": child},
            "second": {"age": 65, "tax_unit_role_input": second},
        }
        return _separate_return_pairs(tax_units, people)

    # HEAD and an adult DEPENDENT, then no roles entered beside a minor.
    assert pairs(1, 3, 22, 1) == [["first", "second"]]
    assert pairs(0, 0, 10, 0) == [["first", "second"]]
    assert pairs(1.0, 3.0, 22, True) == [["first", "second"]]
    roles = system.get_variable("tax_unit_role_input").possible_values
    assert [role.name for role in roles] == list(marital_units._ROLE_NAMES)


def test_a_married_family_skips_a_person_input_as_a_child():
    # The role formulas take adults from is_child, so a 21-year-old input as
    # a child doesn't make the married family ambiguous.
    situation = _married_family(
        adult_child={"age": {"2024": 21}, "is_child": {"2024": True}}
    )
    assert _pairs(situation) == [["first", "second"]]


def test_the_adult_age_matches_is_child():
    from policyengine_us.tools import marital_units

    sim = Simulation(
        situation={
            "people": {"minor": {"age": {"2024": 17}}, "adult": {"age": {"2024": 18}}}
        }
    )
    assert sim.calculate("is_child", 2024).tolist() == [
        age < marital_units._ADULT_AGE for age in (17, 18)
    ]


@pytest.mark.parametrize("variable", ["is_tax_unit_spouse", "is_tax_unit_head"])
def test_a_role_input_on_anyone_fills_false_for_the_rest(variable):
    # Core fills the role for everyone once a grandchild supplies it, so the
    # roles have no couple, and neither do the marital units.
    people = {
        "husband": {"age": {"2026": 70}},
        "wife": {"age": {"2026": 68}},
        "grandchild": {"age": {"2026": 10}, variable: {"2026": False}},
    }
    sim = Simulation(situation={"people": people})
    assert len(set(sim.marital_unit.members_entity_id.tolist())) == 3


def test_a_student_input_on_anyone_fills_false_for_the_rest():
    # Another person's is_full_time_student input gives the college student
    # the default false, so the role formulas pair them with their parent.
    people = {
        "parent": {"age": 45},
        "student": {"age": 22, "is_full_time_college_student": True},
        "child": {"age": 10, "is_full_time_student": False},
    }
    assert _fallback_pairs(people) == [["parent", "student"]]


def test_a_reform_to_the_age_limit_changes_the_couple():
    from policyengine_core.reforms import Reform

    people = {"parent": {"age": {"2026": 45}}, "child": {"age": {"2026": 25}}}
    reform = Reform.from_dict(
        {"gov.irs.dependent.ineligible_age.non_student": {"2026-01-01.2100-12-31": 30}},
        country_id="us",
    )
    baseline = Simulation(situation={"people": deepcopy(people)})
    reformed = Simulation(situation={"people": deepcopy(people)}, reform=reform)
    # A 25-year-old fails the baseline age test (under 19) and passes the
    # reformed one (under 30), so only the baseline pairs them.
    assert len(set(baseline.marital_unit.members_entity_id.tolist())) == 1
    assert len(set(reformed.marital_unit.members_entity_id.tolist())) == 2


def test_undated_role_inputs_set_units_for_the_default_input_year():
    # A known limitation: the undated inputs land in 2024, where the
    # grandchild's false spouse input leaves the roles without a couple, so
    # the grandparents get their own units. In 2026, with no role input, the
    # role formulas run again and pair them, which the units don't follow.
    people = {
        "husband": {"age": 70},
        "wife": {"age": 68},
        "grandchild": {"age": 10, "is_tax_unit_spouse": False},
    }
    sim = Simulation(situation={"people": people}, default_input_period=2024)
    assert len(set(sim.marital_unit.members_entity_id.tolist())) == 3
    assert sim.calculate("is_tax_unit_spouse", 2026).tolist() == [False, True, False]


@pytest.mark.parametrize("own_age", [{}, {"age": {"2026": 40}}, {"age": 40}])
@pytest.mark.parametrize(
    "youngest, oldest, couple",
    [(22, 23, False), (30, 35, True), (22, 35, False)],
    ids=["student's ages", "older ages", "both"],
)
def test_an_axis_on_age_decides_who_can_be_a_spouse(youngest, oldest, couple, own_age):
    # A full-time student under 24 can be the parent's qualifying child.
    axis = {
        "name": "age",
        "index": 1,
        "period": "2026",
        "min": youngest,
        "max": oldest,
        "count": 2,
    }
    situation = {
        "people": {
            "parent": {"age": {"2026": 45}},
            "other": {**own_age, "is_full_time_student": {"2026": True}},
        },
        "axes": [[axis]],
    }
    before = deepcopy(situation["people"])
    units = infer_missing_marital_units(situation, "2026", system)["marital_units"]
    assert len(units) == (1 if couple else 2)
    assert situation["people"] == before


def test_parallel_age_axes_match_separate_situations():
    def situation(b_age, c_age):
        return {
            "people": {
                "a": {
                    "age": {"2026": 60},
                    "ms_wd_countable_unearned_income": {"2026-01": 2_000},
                },
                "b": {"age": {"2026": b_age}},
                "c": {"age": {"2026": c_age}},
            },
            "tax_units": {"unit": {"members": ["a", "b", "c"]}},
            "households": {
                "home": {"members": ["a", "b", "c"], "state_code": {"2026": "MS"}}
            },
        }

    sweep = situation(40, 35)
    axis = {"name": "age", "period": "2026", "count": 2}
    sweep["axes"] = [
        [
            {**axis, "index": 1, "min": 40, "max": 50},
            {**axis, "index": 2, "min": 35, "max": 45},
        ]
    ]
    simulation = Simulation(situation=sweep)
    for index, ages in enumerate([(40, 35), (50, 45)]):
        fixed = Simulation(situation=situation(*ages))
        rows = slice(index * 3, (index + 1) * 3)
        # Core numbers each point's marital units consecutively.
        memberships = simulation.marital_unit.members_entity_id[rows]
        np.testing.assert_array_equal(
            memberships - memberships[0], fixed.marital_unit.members_entity_id
        )
        for variable in ("ms_wd_fpg", "ms_wd_unearned_income_eligible"):
            np.testing.assert_array_equal(
                simulation.calculate(variable, "2026-01")[rows],
                fixed.calculate(variable, "2026-01"),
            )

    # In separate dimensions (40, 45) is reachable and changes the couple.
    sweep["axes"] = [[axis] for axis in sweep["axes"][0]]
    assert _fallback_pairs(sweep["people"], axes=sweep["axes"]) == []


def test_parallel_age_and_student_axes_match_separate_situations():
    def situation(age, student):
        return {
            "people": {
                "a": {
                    "age": {"2026": 45},
                    "ms_wd_eligible": {"2026-01": True},
                    "ms_wd_countable_earned_income": {"2026-01": 2_000},
                },
                "b": {
                    "age": {"2026": age},
                    "is_full_time_student": {"2026": student},
                    "ms_wd_eligible": {"2026-01": False},
                },
            },
            "tax_units": {"unit": {"members": ["a", "b"]}},
            "households": {
                "home": {"members": ["a", "b"], "state_code": {"2026": "MS"}}
            },
        }

    sweep = situation(24, True)
    axis = {"index": 1, "period": "2026", "count": 2}
    sweep["axes"] = [
        [
            {**axis, "name": "age", "min": 23, "max": 24},
            {**axis, "name": "is_full_time_student", "min": 0, "max": 1},
        ]
    ]
    simulation = Simulation(situation=sweep)
    premiums = simulation.calculate("ms_wd_premium", "2026-01")
    for index, point in enumerate([(23, False), (24, True)]):
        fixed = Simulation(situation=situation(*point))
        rows = slice(index * 2, (index + 1) * 2)
        np.testing.assert_array_equal(
            premiums[rows], fixed.calculate("ms_wd_premium", "2026-01")
        )

    # Only independent axes can reach age 23 with full-time student status.
    sweep["axes"] = [[axis] for axis in sweep["axes"][0]]
    assert _fallback_pairs(sweep["people"], axes=sweep["axes"]) == []


def test_monthly_age_axis_still_splits_minor_alongside_is_married_axis():
    people = {
        "a": {"age": {"2026": 30}},
        "b": {"monthly_age": {"2026-01": 25}},
    }
    axes = [
        [
            {
                "name": "monthly_age",
                "index": 1,
                "period": "2026-01",
                "min": 15,
                "max": 25,
                "count": 2,
            }
        ],
        [
            {
                "name": "is_married",
                "index": 0,
                "period": "2026",
                "min": 0,
                "max": 1,
                "count": 2,
            }
        ],
    ]
    assert _fallback_pairs(people, axes=axes) == []


def test_is_married_axis_preserves_initial_student_split_alongside_age_sweep():
    people = {
        "a": {"age": {"2026": 30}},
        "b": {"age": {"2026": 23}, "is_full_time_student": {"2026": True}},
    }
    axes = [
        [
            {
                "name": "age",
                "index": 1,
                "period": "2026",
                "min": 24,
                "max": 25,
                "count": 2,
            }
        ],
        [
            {
                "name": "is_married",
                "index": 0,
                "period": "2026",
                "min": 0,
                "max": 1,
                "count": 2,
            }
        ],
    ]
    assert _fallback_pairs(people, axes=axes) == []


def test_complete_residence_history_preserves_mapping_identity():
    units = {
        "a": {"members": ["a", "b"], "marital_unit_lived_apart": {"2025": True}},
        "c": {"members": ["c", "d"]},
    }
    situation = {"marital_units": units}
    result = infer_missing_marital_units(situation)
    assert result is situation
    assert result["marital_units"] is units


def test_filling_residence_history_leaves_supplied_units_unchanged():
    key = "marital_unit_lived_apart"
    situation = {
        "marital_units": {
            "a": {"members": ["a", "b"], key: True},
            "c": {"members": ["c", "d"], key: {"2026": False}},
        }
    }
    original = deepcopy(situation)
    units = infer_missing_marital_units(situation, "2025")["marital_units"]
    assert situation == original
    assert units["a"] == {"members": ["a", "b"], key: {"2025": True, "2026": True}}
    assert units["c"] == original["marital_units"]["c"]


def test_residence_history_respects_each_explicit_change():
    key = "marital_unit_lived_apart"
    situation = {
        "marital_units": {
            "a": {"members": ["a", "b"], key: {2024: True, 2026: False}},
            "c": {"members": ["c", "d"], key: {"2025": False, "2027": True}},
        }
    }
    units = infer_missing_marital_units(situation)["marital_units"]
    assert units["a"][key] == {2024: True, "2025": True, 2026: False, "2027": False}
    assert units["c"][key] == {"2025": False, "2026": False, "2027": True}


@pytest.mark.parametrize(
    "one, two, paired",
    [
        # Either return can say that its spouses live together,
        (True, True, True),
        (None, True, True),
        (True, False, True),
        # in any year that it names.
        ({"2024": True, "2025": False}, None, True),
        # False is the default, so the two families keep them apart.
        (False, False, False),
        (None, None, False),
    ],
)
def test_spouses_who_live_together_pair_across_two_families(one, two, paired):
    situation = {
        "people": {"first": {"age": 65}, "second": {"age": 65}},
        "tax_units": {
            name: {
                "members": [member],
                "filing_status": "SEPARATE",
                "cohabitating_spouses": value,
            }
            for name, member, value in (("a", "first", one), ("b", "second", two))
        },
        "families": {"a": {"members": ["first"]}, "b": {"members": ["second"]}},
        "households": {"home": {"members": ["first", "second"]}},
    }
    units = infer_missing_marital_units(situation, "2024", system)["marital_units"]
    assert (len(units) == 1) is paired
