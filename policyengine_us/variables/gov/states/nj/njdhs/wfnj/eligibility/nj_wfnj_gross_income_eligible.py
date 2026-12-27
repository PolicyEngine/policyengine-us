from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    yearly,
)


class nj_wfnj_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ gross income eligible"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # PDF pages 85-86
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=85",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj
        gross_income = spm_unit("nj_wfnj_gross_income", period)
        payment_levels = spm_unit("nj_wfnj_payment_levels", period)
        max_allowable = np.round(payment_levels * p.income.limit)
        return yearly(gross_income) <= max_allowable * MONTHS_IN_YEAR

    def formula_2019_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj
        size = spm_unit("nj_wfnj_eligible_unit_size", period)
        capped_size = min_(size, p.max_household_size)
        additional = size - capped_size
        limit = p.income.initial_limit
        # N.J.A.C. 10:90-3.3(a), Schedule I sets the whole-dollar limits. Without
        # an eligible member there is no row, so nobody passes.
        max_allowable = (
            limit.amount[max_(capped_size, 1)] + limit.additional_person * additional
        )
        gross_income = spm_unit("nj_wfnj_gross_income", period)
        # Twelve months, because a twelfth of a year's income can have parts of a cent.
        yearly_limit = max_allowable * MONTHS_IN_YEAR
        return (size > 0) & (yearly(gross_income) <= yearly_limit)
