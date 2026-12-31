"""A dependent's investment fees never change the parents' return.

A dependent deducts their own section 212 expenses on their own return. Each
case below is a formula that reads other_limited_miscellaneous_deductions, in
a year when it has an effect. The same couple with a child appears three
times: nobody pays fees, the spouse pays them, or the child pays them. The
spouse's fees must change the result, which shows the formula reads the
input. The child's must leave it exactly as it was.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

FEES = 20_000
READERS = [
    ("TX", 2017, "misc_deduction"),
    ("AL", 2026, "al_misc_deduction"),
    ("AR", 2026, "ar_misc_deduction_joint"),
    ("AR", 2026, "ar_misc_deduction_indiv"),
    ("CA", 2026, "ca_misc_deduction"),
    ("HI", 2025, "hi_misc_deduction"),
    ("IA", 2018, "ia_itemized_deductions_pre_limitation"),
    ("MT", 2017, "mt_misc_deductions_subject_to_floor_joint"),
    ("MT", 2017, "mt_misc_deductions_subject_to_floor_indiv"),
    ("NC", 2017, "nc_claim_of_right_deduction"),
    ("NY", 2026, "ny_misc_deduction"),
    ("WI", 2026, "wi_itemized_deduction_credit_section_68_reduction"),
]


def _situation(state, year):
    situation = {"people": {}, "tax_units": {}, "households": {}}
    for payer in ("nobody", "spouse", "child"):
        family = {
            "head": {
                "age": 45,
                "is_tax_unit_head": True,
                # High enough for Wisconsin's limit; 2% of it is below FEES.
                "employment_income": 500_000,
                "charitable_cash_donations": 10_000,
                # North Carolina reads the fees only beside a repayment.
                "claim_of_right_repayment": 2_500,
            },
            "spouse": {"age": 45, "is_tax_unit_spouse": True},
            "child": {"age": 16, "is_tax_unit_dependent": True},
        }
        if payer != "nobody":
            family[payer]["other_limited_miscellaneous_deductions"] = FEES
        members = []
        for role, values in family.items():
            name = f"{role}_{payer}"
            members.append(name)
            situation["people"][name] = {k: {year: v} for k, v in values.items()}
        situation["tax_units"][payer] = {"members": members}
        situation["households"][payer] = {
            "members": members,
            "state_code": {year: state},
        }
    return situation


@pytest.mark.parametrize("state, year, variable", READERS)
def test_only_the_couples_fees_count(state, year, variable):
    sim = Simulation(situation=_situation(state, year))
    nobody, spouse, child = np.asarray(
        sim.calculate(variable, year, map_to="tax_unit"), dtype=float
    )
    assert spouse != nobody
    assert child == nobody
