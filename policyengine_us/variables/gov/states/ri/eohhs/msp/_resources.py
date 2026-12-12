from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ri_msp_resource_test(person, period, parameters, deem_spouse):
    # 210-RICR-40-05-1 §§ 1.7.2, 1.11.2 and 1.11.7: a co-resident
    # spouse raises the resource limit even when only the applicant's
    # resources count. QI deems the nonapplicant spouse's resources.
    spouse = _ssi_spouse_index(person, period.this_year)
    # Section 1.11.2(A)(2)(b)(1) separates a community applicant from
    # a spouse who receives ongoing Medicaid LTSS, including care at home.
    ltss_spouse = msp_spouse_value(
        person("ri_msp_receives_ongoing_medicaid_ltss", period), spouse
    )
    spouse = where(ltss_spouse, -1, spouse)
    resources = person("ssi_countable_resources", period.this_year)
    p = parameters(period).gov.states.ri.eohhs.msp
    if p.resource_reduction_applies:
        spent = max_(person("ri_msp_resource_reduction_expenses", period), 0)
        resources = max_(resources - spent, 0)
    count_spouse = deem_spouse | msp_spouse_value(
        person("ri_msp_is_applicant", period), spouse
    )
    resources = resources + where(count_spouse, msp_spouse_value(resources, spouse), 0)
    limits = parameters(period).gov.hhs.medicare.savings_programs.eligibility.asset
    return resources <= where(spouse >= 0, limits.couple, limits.individual)
