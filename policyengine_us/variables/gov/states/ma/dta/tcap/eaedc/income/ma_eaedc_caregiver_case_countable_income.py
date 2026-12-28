from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.eligibility.non_financial.ma_eaedc_individual_applicant import (
    eaedc_input_entered,
)


def eaedc_individual_unearned_income(person, period):
    return person("ma_tcap_gross_unearned_income", period) + add(
        person,
        period,
        ["workers_compensation", "child_support_received"],
        options=[DIVIDE],
    )


def eaedc_excludes_all_income(person, period):
    return person("receives_ssi", period) | person(
        "ma_eaedc_receives_ssp_or_temporary_ssi", period
    )


class ma_eaedc_caregiver_case_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Countable income for a Massachusetts EAEDC individual applicant or care recipient"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=7",
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=16",
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=28",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Types.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap
        disregard = p.eaedc.deductions.income_disregard
        month = person("ma_eaedc_earnings_disregard_month", period)
        percentage_months = disregard.percentage.months
        barred = person("ma_eaedc_earnings_deductions_barred", period)
        gets_flat = (
            ~barred
            & (month > 0)
            & (month <= percentage_months + disregard.flat_only_months)
        )
        gets_percentage = gets_flat & (month <= percentage_months)

        wages = person("ma_tcap_gross_earned_income", period)
        work_deduction = where(barred, 0, p.deductions.work_related_expenses.amount)
        after_flat = max_(
            wages - work_deduction - where(gets_flat, disregard.flat, 0), 0
        )
        # Subtract one third before rounding the combined income to cents.
        after_disregard = where(gets_percentage, after_flat * 2 / 3, after_flat)
        entered = eaedc_input_entered(
            person, period, "ma_eaedc_earnings_disregard_month"
        )
        calendar = person("ma_eaedc_earned_income_after_disregard_person", period)
        after_disregard = where(entered | barred, after_disregard, calendar)
        care_deduction = person("ma_eaedc_allowable_dependent_care_deduction", period)
        # 106 CMR 704.275(B)(3) protects roomer and boarder income.
        roomer = person("ma_tcap_roomer_and_boarder_income", period)
        calendar_share = (
            1 - disregard.percentage.rate
            if period.start.month <= percentage_months
            else 1
        )
        share = where(
            entered | barred, where(gets_percentage, 2 / 3, 1), calendar_share
        )
        protected = min_(after_disregard, roomer * share)
        earned = max_(after_disregard - max_(care_deduction, 0), protected)

        unearned = eaedc_individual_unearned_income(person, period)
        total = np.round(earned + unearned, 2)
        return where(eaedc_excludes_all_income(person, period), 0, total)
