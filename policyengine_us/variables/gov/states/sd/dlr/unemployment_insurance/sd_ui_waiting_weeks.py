from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._continuing_claim import (
    had_payable_week_last_year,
)


class sd_ui_waiting_weeks(Variable):
    documentation = """
    Unpaid waiting weeks that the model takes out of weeks_unemployed this year. A
    claim has one (SDCL § 61-6-1(4)): the claimant handbook calls it the first
    eligible week of an initial claim.

    It is 1 for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank. For a claim that began
    earlier, with a negative start day, it is 0 if something shows that the week was
    served by January 1:
    - sd_ui_benefits_already_paid is above zero; or
    - last year's inputs describe the same claim, with a week out of work for which it
      could be paid.
    Otherwise it is 1. An amount of zero in unemployment_insurance_benefits_already_paid
    doesn't show whether the week was served, so if it was, enter last year's weeks too,
    and the claim's history for both years.
    """

    value_type = int
    entity = Person
    label = "South Dakota UI unpaid waiting weeks this year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-1.html",
        "https://dlr.sd.gov/ra/publications/ra-claimant-handbook.pdf#page=22",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        was_served = (start_day < 0) & (
            (person("sd_ui_benefits_already_paid", period) > 0)
            | had_payable_week_last_year(person, period, p.waiting_weeks)
        )
        return where(was_served, 0, p.waiting_weeks)
