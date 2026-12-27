from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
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
        unit_size = spm_unit("ga_tanf_assistance_unit_size", period)
        return ga_tanf_standard_for_size(
            p.standard_of_need, p.max_table_size, unit_size
        )
