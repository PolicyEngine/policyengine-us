from policyengine_us.model_api import *


class az_tanf_fpg_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF needy family FPG rate"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        # A.R.S. § 46-292(P)(2) limits the higher rate to child-only requests.
        p = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit

        marked = spm_unit.members("az_tanf_child_only_applicant", period.this_year)
        return where(spm_unit.any(marked), p.non_parent, p.base)
