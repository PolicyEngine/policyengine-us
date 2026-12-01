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
        rates = parameters(period).gov.states.ma.eec.ccfa.reimbursement_rates
        round_part_day_rate = (
            rates.informal_child_care.round_part_day_rate
            & is_informal_care
            & (reimbursement_multiplier < 1)
        )
        daily_rate = daily_payment * reimbursement_multiplier
        daily_rate = where(round_part_day_rate, round_(daily_rate, 2), daily_rate)
        attending_days_per_month = person(
            "childcare_attending_days_per_month", period.this_year
        )
        return daily_rate * attending_days_per_month
