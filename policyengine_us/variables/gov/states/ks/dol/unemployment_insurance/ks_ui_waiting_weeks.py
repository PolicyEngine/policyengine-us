from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    has_weeks_entered,
)
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    claim_waiting_weeks,
    continues_last_years_claim,
    read_last_year,
)


class ks_ui_waiting_weeks(Variable):
    documentation = """
    Unpaid waiting weeks that the model takes out of weeks_unemployed this year. A
    claim normally needs one, and it "occurs within the benefit year" (K.S.A.
    44-705(d)(1)). Count the waiting week in weeks_unemployed if this is 1. If it
    was served last year, enter last year's weeks_unemployed.

    It is 0 for a new claim filed from April 5 through December 26, 2020, which
    needed none (K.S.A. 44-705(d)(2)(A)(ii)). The start day shows such a claim.
    Otherwise it is 1 for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank. For a claim that began
    earlier, with a negative start day, it is 0 if the entries show that the claim
    served the week before January 1. They show it in two ways:
    - Kansas paid something on the claim before January 1, so that
      ks_ui_benefits_already_paid is above zero.
    - Last year's inputs describe the same claim, with the waiting week in
      weeks_unemployed and a ks_ui_weekly_payable above zero.

    If they don't show it, it is 1, and ks_ui says what the claim gets.
    """

    value_type = int
    entity = Person
    label = "Kansas UI unpaid waiting weeks this year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html"

    def formula(person, period, parameters):
        # Zero for a claim that begins this year.
        was_served = person("ks_ui_benefits_already_paid", period) > 0
        same_claim = continues_last_years_claim(person, period)
        last_year = period.last_year
        if np.any(same_claim):
            # A week counts only for a claim that meets the wage tests and has
            # earnings below the weekly amount, so that it could be paid.
            weekly_payable = read_last_year(
                person, period, parameters, "ks_ui_weekly_payable", same_claim
            )
            could_be_paid = weekly_payable > 0
            covers_the_week = has_weeks_entered(person, last_year) & (
                person("weeks_unemployed", last_year)
                >= person("ks_ui_waiting_weeks", last_year)
            )
            was_served = was_served | (same_claim & could_be_paid & covers_the_week)
        return where(was_served, 0, claim_waiting_weeks(person, period, parameters))
