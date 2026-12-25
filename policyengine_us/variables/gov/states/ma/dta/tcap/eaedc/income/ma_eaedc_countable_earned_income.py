from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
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
        member = person("ma_eaedc_assistance_unit_member", period)
        earnings, deductible_earnings, _ = earned_income_parts(
            person, period, parameters
        )
        dependent_care_deduction = min_(
            spm_unit("ma_eaedc_dependent_care_deduction", period),
            spm_unit.sum(where(member, deductible_earnings, 0)),
        )
        return max_(
            spm_unit.sum(where(member, earnings, 0)) - dependent_care_deduction, 0
        )
