from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class wi_works_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Works income eligible"
    documentation = "Wisconsin Works adopts each new poverty guideline in February."
    definition_period = MONTH
    reference = (
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/03/03.2.1_115_Percent_Gross_Income_Test.htm",
        "https://docs.legis.wisconsin.gov/code/register/2021/790b/insert/dcf101.pdf#page=5",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("wi_works_countable_income", period)
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        p = parameters(period).gov.states.wi.dcf.works.income_limit
        income_limit = monthly_fpg * p.rate
        return countable_income <= income_limit

    def formula_2008_02_01(spm_unit, period, parameters):
        countable_income = spm_unit("wi_works_countable_income", period)
        p = parameters(period).gov.states.wi.dcf.works.income_limit
        year = period.this_year
        size = spm_unit("spm_unit_size", year)
        state_group = spm_unit.household("state_group_str", year)
        # January uses the prior year's federal guideline.
        annual_fpg = fpg(
            size,
            state_group,
            year,
            parameters,
            year_lag=period.start.month < p.fpg_adoption_month,
        )
        income_limit = annual_fpg / MONTHS_IN_YEAR * p.rate
        return countable_income <= income_limit
