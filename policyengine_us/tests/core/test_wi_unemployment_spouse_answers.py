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
