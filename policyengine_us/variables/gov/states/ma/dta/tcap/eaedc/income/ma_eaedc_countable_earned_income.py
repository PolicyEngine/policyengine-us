from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    counted_people,
    earned_income_parts,
)


class ma_eaedc_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-500",  # (B) step 2
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275",  # (B)(3)
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        counted = counted_people(person, period)
        earnings, deductible_earnings, care = earned_income_parts(
            person, period, parameters
        )
        # One unit pools its members' care. A separate applicant's care
        # deduction reduces only their own earnings.
        pooled_deduction = min_(
            spm_unit("ma_eaedc_dependent_care_deduction", period),
            spm_unit.sum(where(counted, deductible_earnings, 0)),
        )
        separate_deduction = spm_unit.sum(
            where(counted, min_(care, deductible_earnings), 0)
        )
        has_separate_applicants = spm_unit.any(
            person("ma_eaedc_separate_applicant", period)
        )
        deduction = where(has_separate_applicants, separate_deduction, pooled_deduction)
        return max_(spm_unit.sum(where(counted, earnings, 0)) - deduction, 0)
