from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_size import (
    ccs_monthly_smi,
)


class tx_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS income eligible"
    definition_period = MONTH
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=24"
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs
        # Get monthly countable income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        # Calculate monthly SMI limit
        smi = ccs_monthly_smi(spm_unit, period, parameters)
        income_limit = smi * p.income.smi_rate
        return monthly_income <= income_limit
