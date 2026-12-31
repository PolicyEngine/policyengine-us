"""An array of military answers, or a survey's column, is everybody's answer.

YAML enters each person's answer by name, so it can't reach these two cases.
"""

import numpy as np
import pandas as pd

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset

YEAR = 2026
NAME = "is_snap_alien_military_connected"
STATUSES = ["CITIZEN", "LEGAL_PERMANENT_RESIDENT"] * 2
# Two homes, each a citizen parent and a resident child in the second year. The
# first child has a parent who served, by the answer given for the child.
ANSWERS = [False, True, False, False]


def test_an_array_set_after_the_situation_answers_for_everybody():
    people, homes = {}, {}
    for home in ("served", "waiting"):
        people[f"{home}_parent"] = {
            "age": {YEAR: 35},
            "employment_income": {YEAR: 3_600},
        }
        people[f"{home}_child"] = {
            "age": {YEAR: 8},
            "years_since_us_entry": {YEAR: 2},
            "immigration_status": {YEAR: "LEGAL_PERMANENT_RESIDENT"},
        }
        homes[home] = {"members": [f"{home}_parent", f"{home}_child"]}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": homes,
            "spm_units": homes,
            "families": homes,
            "households": {
                name: {**home, "state_code": {YEAR: "NE"}}
                for name, home in homes.items()
            },
        }
    )
    simulation.set_input(NAME, YEAR, ANSWERS)
    # 468 NAC 2-003(E) lifts the five years. 468 NAC 3-005: $897 - $150 = $747 is
    # over 55% of $897, so the grant is $493 a month.
    grants = simulation.calculate("ne_adc", YEAR)
    np.testing.assert_allclose(grants, [12 * 493, 0], atol=0.01)


def test_a_survey_column_answers_for_everybody():
    ids, homes = [1, 2, 3, 4], [1, 1, 2, 2]
    dataset = USSingleYearDataset(
        time_period=YEAR,
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_household_id": homes,
                "person_tax_unit_id": homes,
                "person_spm_unit_id": homes,
                "person_family_id": homes,
                "person_marital_unit_id": ids,
                "age": [35, 8, 35, 8],
                "years_since_us_entry": [5, 2, 5, 2],
                NAME: ANSWERS,
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "state_fips": [31, 31],
                "household_weight": [1.0, 1.0],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": ids}),
    )
    simulation = Microsimulation(dataset=dataset, dataset_end_year=YEAR)
    status = simulation.tax_benefit_system.variables["immigration_status"]
    simulation.set_input(
        "immigration_status", YEAR, status.possible_values.encode(np.array(STATUSES))
    )
    eligible = simulation.calculate("ne_adc_immigration_status_eligible", YEAR)
    np.testing.assert_array_equal(np.asarray(eligible), [True, True, True, False])
