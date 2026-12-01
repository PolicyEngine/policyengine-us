from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._deductions import (
    mfip_budget_members,
)


class mn_mfip_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.3"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross = person("mn_mfip_gross_unearned_income", period)
        rsdi_exclusion = person("mn_mfip_rsdi_income_exclusion", period)
        unearned = spm_unit.sum(
            (gross - rsdi_exclusion) * mfip_budget_members(person, period)
        )
        return unearned - spm_unit("mn_mfip_child_support_income_exclusion", period)
