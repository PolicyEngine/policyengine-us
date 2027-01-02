from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_budgets_stepfamily import (
    can_leave_people_out_each_month,
)


class nd_tanf_can_leave_people_out_all_year(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Entries let people be left out of the North Dakota TANF household all year"
    documentation = (
        "Whether the entries for each month of the year that has an eligible child "
        "let people be left out, and show who pays for child care. "
        "nd_tanf_budgets_stepfamily asks for this in every month."
    )
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )

    def formula(spm_unit, period, parameters):
        return can_leave_people_out_each_month(spm_unit, period, parameters)
