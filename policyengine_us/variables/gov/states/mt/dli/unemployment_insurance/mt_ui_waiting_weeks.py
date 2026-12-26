from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    continues_last_years_claim,
)


class mt_ui_waiting_weeks(Variable):
    documentation = """
    Unpaid waiting weeks that the model takes out of weeks_unemployed this year.
    A benefit year has one (MCA 39-51-2104(1)(c)). Count the waiting week in
    weeks_unemployed if this is 1. If it was served last year, enter last year's
    weeks_unemployed.

    It is 1 for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank. A first claim that
    began earlier, with a negative start day, has normally served the week by
    January 1, so it is 0.

    A claimant paid in an earlier benefit year must first meet the test for a
    later one (39-51-2107), because a week is not a waiting week "unless the
    individual was eligible for benefits during the week"
    (39-51-2104(1)(c)(ii)). Enough pay alone doesn't show such a week. So for
    that claimant's earlier claim it is 0 only if one of these does:
    - mt_ui_benefits_already_paid is above zero;
    - last year's inputs describe the same claim and give at least one week in
      weeks_unemployed in which the claimant met the test. Enter the claim
      history and the state for that year too.
    Otherwise it is 1.
    """

    value_type = int
    entity = Person
    label = "Montana UI unpaid waiting weeks this year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0040/0390-0510-0210-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        began_earlier = start_day < 0
        if not np.any(began_earlier):
            return where(began_earlier, 0, p.waiting_weeks)
        was_paid = "unemployment_insurance_received_in_prior_benefit_year"
        served_last_year = person("mt_ui_benefits_already_paid", period) > 0
        same_claim = continues_last_years_claim(person, period)
        if np.any(same_claim):
            last_year = period.last_year
            # A week pays only an eligible claimant with earnings below the limit.
            # Without both, it was no waiting week either.
            was_eligible = person("mt_ui_weekly_payable", last_year) > 0
            weeks_last_year = person("weeks_unemployed", last_year)
            served_last_year = served_last_year | (
                same_claim
                & person(was_paid, last_year)
                & was_eligible
                & (weeks_last_year >= p.waiting_weeks)
            )
        is_served = began_earlier & (~person(was_paid, period) | served_last_year)
        return where(is_served, 0, p.waiting_weeks)
