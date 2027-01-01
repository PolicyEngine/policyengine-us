import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize(
    "original, replacement, subtraction",
    [
        # A true value replaces the omitted row's false default.
        (True, [True, True], 1_000),
        # Only the entered row changes. The other false is now explicit.
        (False, [True, False], 7_000),
    ],
)
def test_replacement_supplies_every_return(original, replacement, subtraction):
    name = "wi_unemployment_lived_with_spouse"
    situation = {
        "people": {
            "alex": {
                "age": {2026: 42},
                "employment_income": {2026: 11_500},
                "unemployment_compensation": {2026: 2_000},
            },
            "sam": {
                "age": {2026: 36},
                "employment_income": {2026: 6_000},
                "unemployment_compensation": {2026: 8_000},
            },
        },
        "marital_units": {"couple": {"members": ["alex", "sam"]}},
        "tax_units": {
            "first": {
                "members": ["alex"],
                "filing_status": {2026: "SEPARATE"},
                name: {2026: original},
            },
            "second": {"members": ["sam"], "filing_status": {2026: "SEPARATE"}},
        },
        "households": {
            person: {"members": [person], "state_code": {2026: "WI"}}
            for person in ("alex", "sam")
        },
    }
    for entity in ("families", "spm_units"):
        situation[entity] = {
            person: {"members": [person]} for person in ("alex", "sam")
        }
    simulation = Simulation(situation=situation)
    simulation.set_input(name, 2026, replacement)
    assert (
        simulation.calculate("wi_unemployment_spouse_residence", 2026).tolist()
        == replacement
    )
    # Schedule SB, Box B: 8,000 less half of 14,000 or of 14,000 - 12,000.
    assert (
        simulation.calculate("wi_unemployment_compensation_subtraction", 2026)[1]
        == subtraction
    )


def test_identical_replacement_keeps_claiming_parents_yes():
    name = "wi_unemployment_lived_with_spouse"
    situation = {
        "people": {
            "a": {
                "age": {2026: 25},
                "tax_unit_role_input": {2026: "HEAD"},
                "employment_income": {2026: 6_000},
                "unemployment_compensation": {2026: 9_000},
            },
            "b": {
                "age": {2026: 20},
                "tax_unit_role_input": {2026: "DEPENDENT"},
                "is_full_time_student": {2026: True},
            },
            "c": {"age": {2026: 50}, "tax_unit_role_input": {2026: "HEAD"}},
        },
        "marital_units": {
            "couple": {"members": ["a", "b"]},
            "parent": {"members": ["c"]},
        },
        "tax_units": {
            "a": {"members": ["a"], "filing_status": {2026: "SEPARATE"}},
            "c": {"members": ["c", "b"], name: {2026: True}},
        },
    }
    for entity in ("families", "spm_units", "households"):
        situation[entity] = {
            "a": {"members": ["a"]},
            "c": {"members": ["c", "b"]},
        }
    for home in situation["households"].values():
        home["state_code"] = {2026: "WI"}
    simulation = Simulation(situation=situation)
    # The identical array leaves A's no indistinguishable from a blank.
    # A therefore keeps C's yes.
    simulation.set_input(name, 2026, [False, True])
    assert simulation.calculate("wi_unemployment_spouse_residence", 2026).tolist() == [
        True,
        True,
    ]
    # Schedule SB: 9,000 - 15,000 / 2 = 1,500.
    assert (
        simulation.calculate("wi_unemployment_compensation_subtraction", 2026)[0]
        == 1_500
    )


@pytest.mark.parametrize(
    "replacement, expected",
    [
        (None, [7_500, 7_500]),
        ([False, True], [1_500, 7_500]),
        ([True, True], [7_500, 7_500]),
    ],
)
def test_six_month_replacement_answers_every_return(replacement, expected):
    name = "eitc_spouses_lived_apart_last_six_months"
    situation = {
        "people": {
            person: {
                "age": {2026: age},
                "is_separated": {2026: True},
                "employment_income": {2026: 6_000},
                "unemployment_compensation": {2026: 9_000},
            }
            for person, age in (("a", 35), ("b", 34))
        },
    }
    for entity in ("marital_units", "tax_units", "families", "spm_units", "households"):
        situation[entity] = {person: {"members": [person]} for person in ("a", "b")}
    for home in situation["households"].values():
        home["state_code"] = {2026: "WI"}
    situation["tax_units"]["b"][name] = {2026: True}
    simulation = Simulation(situation=situation)
    if replacement is not None:
        simulation.set_input(name, 2026, replacement)
    # Schedule SB, box B subtracts half of 15,000 above a base of zero
    # for an explicit no, or 12,000 for a blank or yes, from 9,000.
    assert (
        simulation.calculate("wi_unemployment_compensation_subtraction", 2026).tolist()
        == expected
    )
