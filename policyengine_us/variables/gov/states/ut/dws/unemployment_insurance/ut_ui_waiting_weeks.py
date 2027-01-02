from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ut.dws.unemployment_insurance._continuing_claim import (
    had_payable_week_last_year,
)


class ut_ui_waiting_weeks(Variable):
    documentation = """
    Unpaid waiting weeks that the model takes out of weeks_unemployed this year. Utah
    Code § 35A-4-403(1)(d) asks for "a waiting period of one week for each benefit
    year", in a week for which the claimant "was eligible for benefits".

    It is 1 for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank. For a claim that began
    earlier, with a negative start day, it is 0 if something shows that the week was
    served by January 1:
    - ut_ui_benefits_already_paid is above zero; or
    - last year's inputs describe the same claim, with a week out of work for which it
      could be paid.
    Otherwise it is 1. An amount of zero in unemployment_insurance_benefits_already_paid
    doesn't show whether the week was served, so if it was, enter last year's weeks too,
    and the claim's history for both years. In 2015 only an amount above zero shows it,
    because the model doesn't use 2014's inputs.
    """

    value_type = int
    entity = Person
    label = "Utah UI unpaid waiting weeks this year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://jobs.utah.gov/ui/jobseeker/claimantguide.pdf#page=18",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        was_served = (start_day < 0) & (
            (person("ut_ui_benefits_already_paid", period) > 0)
            | had_payable_week_last_year(person, period, p.waiting_weeks)
        )
        return where(was_served, 0, p.waiting_weeks)
