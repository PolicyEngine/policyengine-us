from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.eligibility.sd_tanf_school_attendance import (
    SDTANFSchoolAttendance,
)


def earned_income_after_disregard(gross_earned, period, parameters):
    p = parameters(period).gov.states.sd.dss.tanf.income.earned_income_disregard
    # Per ARSD 67:10:03:05: Each employed member receives
    # $90 flat deduction + 20% of remaining gross earned income
    after_flat = max_(gross_earned - p.flat_deduction, 0)
    return after_flat * (1 - p.percentage)


def countable_earned_income(person, period, parameters, gross_earned):
    age = person("age_in_month", period)
    attendance = person("sd_tanf_school_attendance", period)
    full_time_secondary = attendance == SDTANFSchoolAttendance.FULL_TIME_SECONDARY
    at_least_half_time = attendance != SDTANFSchoolAttendance.BELOW_HALF_TIME
    student_of_eligible_age = ((age < 18) & at_least_half_time) | (
        (age < 19) & full_time_secondary
    )
    meets_dependency_conditions = person(
        "sd_tanf_meets_child_dependency_conditions", period
    )
    countable_earned = earned_income_after_disregard(gross_earned, period, parameters)
    return where(
        student_of_eligible_age & meets_dependency_conditions, 0, countable_earned
    )


class sd_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "South Dakota TANF countable earned income for person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/7076.pdf#page=1",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A05.html",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        gross_earned = person("tanf_gross_earned_income", period)
        return earned_income_after_disregard(gross_earned, period, parameters)

    def formula_2009_12_21(person, period, parameters):
        gross_earned = person("tanf_gross_earned_income", period)
        return countable_earned_income(person, period, parameters, gross_earned)
