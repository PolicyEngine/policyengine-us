"""Exercise Pell eligibility through Core reforms, caches and branch inputs."""

import numpy as np
from policyengine_core.reforms import Reform
from policyengine_us import Simulation
from policyengine_us.model_api import Variable


def _students(formula, *head_contributions):
    people = {
        f"person{i}": {
            "cost_of_attending_college": {2022: 20_000},
            "pell_grant_months_in_school": {2022: 9},
            "pell_grant_formula": {2022: formula},
            "pell_grant_head_contribution": {2022: head},
            "pell_grant_dependent_available_income": {2022: 7_040},
            "pell_grant_dependent_allowances": {2022: 7_040},
            "pell_grant_simplified_formula_applies": {2022: False},
        }
        for i, head in enumerate(head_contributions, 1)
    }
    unit = {"members": list(people), "pell_grant_primary_income": {2022: 70_000}}
    return Simulation(situation={"people": people, "tax_units": {"unit": unit}})


def test_reformed_efc_controls_both_sides_of_the_cutoff():
    class ReplaceEFC(Reform):
        def apply(self):
            class pell_grant_efc(Variable):
                def formula(person, period, parameters):
                    return np.array([7_000, 0])

            self.update_variable(pell_grant_efc)

    sim = _students("B", 0, 10_000)
    sim.apply_reform(ReplaceEFC)
    assert sim.calculate("pell_grant", 2022).tolist() == [0, 6_895]


def test_neutralized_efc_overrides_the_head_contribution():
    class NeutralizeEFC(Reform):
        def apply(self):
            self.neutralize_variable("pell_grant_efc")

    sim = _students("A", 10_000)
    sim.apply_reform(NeutralizeEFC)
    assert sim.calculate("pell_grant", 2022).tolist() == [6_895]


def test_reformed_student_contribution_moves_efc_above_the_cutoff():
    class StudentContribution(Reform):
        def apply(self):
            class pell_grant_dependent_contribution(Variable):
                def formula(person, period, parameters):
                    return 1

            self.update_variable(pell_grant_dependent_contribution)

    sim = _students("A", 6_206)
    sim.apply_reform(StudentContribution)
    assert sim.calculate("pell_grant_efc", 2022).tolist() == [6_207]
    assert sim.calculate("pell_grant", 2022).tolist() == [0]


def test_cached_and_inherited_worksheet_efc():
    sim = _students("A", 6_205, 6_205)
    sim.set_input("pell_grant_dependent_available_income", 2022, [7_041, 7_041])
    sim.set_input("pell_grant_countable_assets", 2022, [2, 3])
    # The income contribution rounds to $1 for both students. Only the
    # second asset contribution rounds up, crossing GEN-22-04's $6,206 limit.
    assert sim.calculate("pell_grant_efc", 2022).tolist() == [6_206, 6_207]
    branch = sim.get_branch("inherited")
    assert sim.calculate("pell_grant", 2022).tolist() == [692, 0]
    assert branch.calculate("pell_grant", 2022).tolist() == [692, 0]


def test_inherited_efc_inputs_override_opposite_head_contributions():
    sim = _students("B", 7_000, 0)
    sim.set_input("pell_grant_efc", 2022, [6_206.499, 6_206.500])
    branch = sim.get_branch("supplied")
    assert branch.calculate("pell_grant", 2022).tolist() == [692, 0]


def test_one_simulation_across_efc_and_sai_award_years():
    years = range(2015, 2028)
    student = {
        "cost_of_attending_college": dict.fromkeys(years, 20_000),
        "pell_grant_months_in_school": dict.fromkeys(years, 9),
        "pell_grant_efc": dict.fromkeys(years, 0),
        "pell_grant_sai": dict.fromkeys(years, 0),
        "pell_grant_eligibility_type": dict.fromkeys(years, "MAXIMUM"),
    }
    sim = Simulation(situation={"people": {"student": student}})
    awards = np.array([sim.calculate("pell_grant", year)[0] for year in years])
    assert np.isfinite(awards).all()
    assert awards.tolist() == [
        5_775,
        5_815,
        5_920,
        6_095,
        6_195,
        6_345,
        6_495,
        6_895,
        7_395,
        7_395,
        7_395,
        7_395,
        7_395,
    ]
