from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wi.dcf.works.income.wi_works_countable_income import (
    unit_income,
)


def _annual_guideline(size, state_group, year, parameters):
    history = parameters(year).gov.states.wi.dcf.works.income_limit.historical_fpg
    if history.first_person:
        return history.first_person + history.additional_person * (size - 1)
    return fpg(size, state_group, year, parameters)


class wi_works_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Works income eligible"
    documentation = "Wisconsin Works adopts each new poverty guideline in February."
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/document/statutes/49.145(3)(b)",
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
        countable_income = unit_income(spm_unit, period, parameters)
        p = parameters(period).gov.states.wi.dcf.works.income_limit
        year = period.this_year
        member = spm_unit.members("wi_works_group_member", year)
        size = spm_unit("spm_unit_size", year) - spm_unit.sum(~member)
        state_group = spm_unit.household("state_group_str", year)
        month = period.start.month
        application_day = spm_unit("wi_works_application_day", period)
        use_prior = (month < p.fpg_adoption_month) | (
            (month == p.fpg_adoption_month)
            & (application_day > 0)
            & (application_day < p.fpg_adoption_day)
        )
        annual_fpg = where(
            use_prior,
            _annual_guideline(size, state_group, year.last_year, parameters),
            _annual_guideline(size, state_group, year, parameters),
        )
        # Candidate: us-wi:works-income-limit-calculation
        limit_cents = np.round(annual_fpg.astype(np.float64) * p.rate * 100)
        income_cents = np.round(
            countable_income.astype(np.float64) * MONTHS_IN_YEAR * 100
        )
        unit_limit = spm_unit("spm_unit_fpg", period) * p.rate
        return where(
            spm_unit("wi_works_group_is_known", year),
            income_cents <= limit_cents,
            countable_income <= unit_limit,
        )
