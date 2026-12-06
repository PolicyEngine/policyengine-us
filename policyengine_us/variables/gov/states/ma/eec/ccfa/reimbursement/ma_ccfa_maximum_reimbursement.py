from policyengine_us.model_api import *


class ma_ccfa_maximum_reimbursement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts Child Care Financial Assistance (CCFA) maximum reimbursement amount per child"
    unit = USD
    reference = "https://www.mass.gov/doc/fiscal-year-2025-child-care-financial-assistance-daily-reimbursement-rates/download"
    definition_period = MONTH
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        daily_payment = person("ma_ccfa_uncapped_daily_payment", period)
        reimbursement_multiplier = person("ma_ccfa_reimbursement_ratio", period)
        provider_type = person("ma_ccfa_care_provider_type", period)
        is_informal_care = (
            provider_type == provider_type.possible_values.INFORMAL_CHILD_CARE
        )
        rates = parameters(
            period
        ).gov.states.ma.eec.ccfa.reimbursement_rates.informal_child_care
        daily_rate = daily_payment * reimbursement_multiplier
        relative_home = person("ma_ccfa_is_in_relatives_home_care", period)
        # Before the first published schedule, use the hours-based rate.
        informal_part_day_rate = where(
            relative_home,
            getattr(rates, "relative_home_part_day", daily_rate),
            getattr(rates, "child_home_part_day", daily_rate),
        )
        daily_rate = where(
            is_informal_care & (reimbursement_multiplier < 1),
            informal_part_day_rate,
            daily_rate,
        )
        attending_days_per_month = person(
            "childcare_attending_days_per_month", period.this_year
        )
        return daily_rate * attending_days_per_month
