from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import storage_error


class ia_fip_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa FIP gross income eligible"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=20"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.income
        gross_income = spm_unit("ia_fip_gross_income", period)
        standard_of_need = spm_unit("ia_fip_standard_of_need", period)
        gross_income_limit = (
            standard_of_need.astype(np.float64) * p.gross_income_limit_percent
        )
        # Compare the amounts themselves. Income may equal the limit.
        excess = gross_income.astype(np.float64) - gross_income_limit
        return excess <= storage_error(gross_income_limit)
