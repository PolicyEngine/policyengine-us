from policyengine_us.model_api import *


class ma_ccfa_center_based_reimbursement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts Child Care Financial Assistance (CCFA) center-based care reimbursement amount per child"
    unit = USD
    reference = (
        "https://www.mass.gov/doc/eecfy26-rate-increase-chart/download#page=1",
        "https://www.mass.gov/doc/aging-up-of-placements-0/download#page=3",
    )
    definition_period = MONTH
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.reimbursement_rates.center_based
        region = person.household("ma_ccfa_region", period)
        age_category = person("ma_ccfa_child_age_category", period)
        schedule_type = person("ma_ccfa_schedule_type", period)
        ages = age_category.possible_values
        early_education_rates = p.early_education[region]
        scheduled_rate = where(
            age_category == ages.SCHOOL_AGE,
            p.school_age[region][age_category][schedule_type],
            early_education_rates[age_category],
        )

        # An infant or toddler placement ends on the day the child ages up.
        previous_rate = select(
            [age_category == ages.TODDLER, age_category == ages.PRESCHOOL],
            [early_education_rates.INFANT, early_education_rates.TODDLER],
            default=scheduled_rate,
        )
        attending_days = person("childcare_attending_days_per_month", period.this_year)
        previous_days = person(
            "ma_ccfa_center_based_days_in_previous_age_group", period
        )
        previous_share = np.clip(previous_days, 0, max_(attending_days, 0)) / max_(
            attending_days, 1
        )
        # Weight the daily rates by the paid days in each placement.
        return scheduled_rate + previous_share * (previous_rate - scheduled_rate)
