from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.tanf.income.nv_tanf_earned_income_after_disregard import (
    nv_tanf_net_of_work_expense,
)


class nv_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF income eligible"
    definition_period = MONTH
    reference = (
        # PDF pages 20-21
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=20",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-c_140.pdf#page=1",
        # PDF pages 1-2
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-c_180.pdf#page=1",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        gross_income_limit = nv_tanf_gross_income_limit(spm_unit, period, parameters)

        gross_income = add(
            spm_unit,
            period,
            ["nv_tanf_gross_earned_income", "tanf_gross_unearned_income"],
        )

        passes_gross_test = gross_income <= gross_income_limit
        countable_income = nv_tanf_initial_countable_income(
            spm_unit, period, parameters
        )
        need_standard = spm_unit("nv_tanf_need_standard", period)
        passes_need_test = countable_income <= need_standard

        # Prior-month receipt distinguishes an ongoing case from an intake
        # calculation in the first reported month.
        ongoing = spm_unit("is_tanf_enrolled", period.last_month)
        return ongoing | (passes_gross_test & passes_need_test)


def nv_tanf_initial_countable_income(spm_unit, period, parameters):
    countable_income = spm_unit("nv_tanf_countable_income", period)
    person = spm_unit.members
    payment_exempt = person("nv_tanf_student_earnings_exempt_for_payment", period)
    gross = person("nv_tanf_gross_earned_income", period)
    # Table V includes student earnings that only Table VI excludes.
    added_earnings = spm_unit.sum(
        payment_exempt * nv_tanf_net_of_work_expense(gross, period, parameters)
    )
    earnings = spm_unit("nv_tanf_countable_earned_income", period)
    care = spm_unit("nv_tanf_dependent_care_deduction", period)
    unused_care = max_(care - earnings, 0)
    return countable_income + max_(added_earnings - unused_care, 0)


def nv_tanf_gross_income_limit(spm_unit, period, parameters):
    tanf = parameters(period).gov.states.nv.dwss.tanf
    rate = tanf.income.gross_income_limit_rate
    update_month = tanf.income.gross_income_fpg_update_month
    if not update_month:
        return spm_unit("spm_unit_fpg", period) * rate

    # The April chart uses the previous guideline year through March.
    prior_year = period.start.month < update_month
    guideline_year = period.last_year if prior_year else period.this_year
    guideline = parameters(guideline_year).gov.hhs.fpg
    first_person = guideline.first_person.CONTIGUOUS_US
    additional_person = guideline.additional_person.CONTIGUOUS_US
    size = spm_unit("spm_unit_size", period.this_year)
    chart_size = min_(size, tanf.max_unit_size)
    fpg_amount = first_person + (chart_size - 1) * additional_person
    chart_limit = np.ceil(fpg_amount * rate / MONTHS_IN_YEAR)
    # For larger households, add the chart's whole-dollar increment per person.
    chart_increment = np.ceil(additional_person * rate / MONTHS_IN_YEAR)
    return chart_limit + max_(size - chart_size, 0) * chart_increment
