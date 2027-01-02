"""An array set after the situation is an assessment of every family."""

from policyengine_us import Simulation


def two_families(wages, entries):
    """Two families of one parent and one child, all in Alabama."""
    people, groups = {}, {}
    for name, wage in zip(("first", "second"), wages):
        parent, child = f"{name}_parent", f"{name}_child"
        people[parent] = {"age": {"2026": 32}, "employment_income": {"2026": wage}}
        people[child] = {"age": {"2026": 4}}
        groups[name] = {"members": [parent, child]}
    return Simulation(
        situation={
            "people": people,
            "tax_units": groups,
            "families": groups,
            "spm_units": {name: {**group, **entries} for name, group in groups.items()},
            "households": {
                name: {**group, "state_code": {"2026": "AL"}}
                for name, group in groups.items()
            },
        }
    )


def test_an_array_of_assessed_incomes_covers_every_family():
    # The wages alone would give the opposite answers.
    simulation = two_families(wages=(60_000, 0), entries={})
    simulation.set_input("al_ccsp_countable_income", "2026-06", [2_644, 2_645])
    # June 2026 scale for two: $21,150 x 1.50 / 12 = $2,643.75, printed as $2,644.
    eligible = simulation.calculate("al_ccsp_income_eligible", "2026-06")
    assert eligible.tolist() == [True, False]


def test_an_array_of_median_incomes_covers_every_family():
    award = {
        "al_ccsp_enrolled": {"2026-06": True},
        "al_ccsp_renewal_month": {"2026-06": 202701},
    }
    simulation = two_families(wages=(40_800, 40_801), entries=award)
    simulation.set_input("hhs_smi", 2026, [48_000, 48_000])
    # $48,000 x 85% = $40,800. The calculated median for two would allow
    # $98,700 x 68% x 85% = $57,048.60.
    eligible = simulation.calculate("al_ccsp_income_eligible", "2026-06")
    assert eligible.tolist() == [True, False]
