"""A dated reform of the accepted Social Security card types works by year.

Five rules accept the card types listed in an ``eligible_ssn_card_type``
parameter, and count a noncitizen whose status allows work as
NON_CITIZEN_VALID_EAD. A YAML test can only set a parameter for every year at
once, so this one checks that each rule reads its list in the year it is asked
about. It builds one reformed model.
"""

import numpy as np

from policyengine_us import Simulation

CTC = "gov.irs.credits.ctc.eligible_ssn_card_type"
DEDUCTION = "gov.irs.deductions.{}.eligible_ssn_card_type"
RULES = {
    "meets_ctc_identification_requirements": CTC,
    "meets_ctc_child_identification_requirements": CTC,
    "tip_income_deduction_eligible_person": DEDUCTION.format("tip_income"),
    "overtime_income_deduction_eligible_person": DEDUCTION.format("overtime_income"),
    "additional_senior_deduction_eligible_person": DEDUCTION.format("senior_deduction"),
}
PEOPLE = {
    "citizen": ("CITIZEN", "CITIZEN"),
    "work_permit": ("NON_CITIZEN_VALID_EAD", "DACA"),
    "permanent_resident": ("OTHER_NON_CITIZEN", "LEGAL_PERMANENT_RESIDENT"),
    "status_not_given": ("OTHER_NON_CITIZEN", "CITIZEN"),
    "no_number": ("NONE", "LEGAL_PERMANENT_RESIDENT"),
}
CURRENT_LAW = [True, True, True, False, False]
# Year -> (accepted card types, who is accepted, in the order of PEOPLE).
REFORM = {
    # Citizens only: a green card holder is refused like any noncitizen.
    2026: (["CITIZEN"], [True, False, False, False, False]),
    # Every noncitizen with a number, an ITIN included.
    2027: (
        ["CITIZEN", "NON_CITIZEN_VALID_EAD", "OTHER_NON_CITIZEN"],
        [True, True, True, True, False],
    ),
}
YEARS = range(2025, 2029)


def test_each_rule_reads_its_card_type_list_by_year():
    simulation = Simulation(
        situation={
            "people": {
                name: {
                    "age": {year: 70 for year in YEARS},
                    "ssn_card_type": {year: card_type for year in YEARS},
                    "immigration_status": {year: status for year in YEARS},
                }
                for name, (card_type, status) in PEOPLE.items()
            },
            "tax_units": {name: {"members": [name]} for name in PEOPLE},
            "marital_units": {name: {"members": [name]} for name in PEOPLE},
        },
        reform={
            path: {
                f"{year}-01-01.{year}-12-31": accepted
                for year, (accepted, _) in REFORM.items()
            }
            for path in set(RULES.values())
        },
    )
    for year in YEARS:
        expected = REFORM[year][1] if year in REFORM else CURRENT_LAW
        for rule in RULES:
            np.testing.assert_array_equal(
                simulation.calculate(rule, year), expected, f"{rule} in {year}"
            )
