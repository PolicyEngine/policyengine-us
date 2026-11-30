from policyengine_us.model_api import *


class ma_eaedc_caregiver_case_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Countable income per person for a Massachusetts EAEDC caregiver case"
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
        gets_flat = (month > 0) & (
            month <= percentage_months + disregard.flat_only_months
        )
        gets_percentage = gets_flat & (month <= percentage_months)

        wages = person("ma_tcap_gross_earned_income", period)
        work_deduction = p.deductions.work_related_expenses.amount
        after_flat = max_(
            wages - work_deduction - where(gets_flat, disregard.flat, 0), 0
        )
        # Subtract exactly one third without rounding at the income limit.
        after_disregard = where(gets_percentage, after_flat * 2 / 3, after_flat)
        care_deduction = person("ma_eaedc_allowable_dependent_care_deduction", period)
        earned = max_(after_disregard - max_(care_deduction, 0), 0)

        unearned = person("ma_tcap_gross_unearned_income", period) + person(
            "workers_compensation", period, options=[DIVIDE]
        )
        receives_ssi = person("receives_ssi", period)
        return where(receives_ssi, 0, earned + unearned)
