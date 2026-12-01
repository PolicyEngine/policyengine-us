from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._spouse_allocation import (
    assistance_unit_size,
)


class ga_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1525/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
        unit_size = assistance_unit_size(spm_unit, period)

        # Standard amounts for units up to max_table_size
        max_table_size = p.max_table_size
        capped_unit_size = min_(unit_size, max_table_size)
        standard_amount = p.standard_of_need.base[capped_unit_size]

        # Add increment for each additional person beyond max_table_size
        additional_members = max_(unit_size - max_table_size, 0)
        increment = additional_members * p.standard_of_need.additional

        return standard_amount + increment
