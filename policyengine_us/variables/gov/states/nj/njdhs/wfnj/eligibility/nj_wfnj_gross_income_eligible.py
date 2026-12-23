from policyengine_us.model_api import *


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
        return gross_income <= max_allowable

    def formula_2019_08_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj
        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_household_size)
        additional = size - capped_size
        limit = p.income.initial_limit
        # N.J.A.C. 10:90-3.3(a), Schedule I sets the whole-dollar limits.
        max_allowable = limit.amount[capped_size] + limit.additional_person * additional
        return spm_unit("nj_wfnj_gross_income", period) <= max_allowable
