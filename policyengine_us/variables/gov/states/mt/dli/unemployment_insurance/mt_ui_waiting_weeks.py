from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    had_eligible_week_last_year,
    has_new_history,
)


class mt_ui_waiting_weeks(Variable):
    documentation = """
    Unpaid waiting weeks that the model takes out of weeks_unemployed this year.
    A benefit year has one (MCA 39-51-2104(1)(c)). Count the waiting week in
    weeks_unemployed if this is 1. If it was served last year, enter last year's
    weeks_unemployed.

    It is 1 for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank. For a claim that
    began earlier, with a negative start day, it is 0 only if something shows
    that the week was served by January 1:
    - mt_ui_benefits_already_paid is above zero;
    - last year's inputs describe the same claim and give at least one week in
      weeks_unemployed in which the claimant was eligible, because a week is not
      a waiting week "unless the individual was eligible for benefits during the
      week" (39-51-2104(1)(c)(ii)). A claimant paid in an earlier benefit year
      must have met the test for a later one (39-51-2107) by then, so enter the
      claim history and the state for that year too.
    Otherwise it is 1. If last year's start day is blank, if last year has zero weeks,
    or if its inputs give the week and leave out only the claim history, or only the pay
    since the earlier paid benefit year, mt_ui pays the claim as one whose waiting week
    is unknown. Zero pay counts as left out.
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
        served_last_year = person("mt_ui_benefits_already_paid", period) > 0
        had_week = had_eligible_week_last_year(person, period, parameters)
        if np.any(had_week):
            served_last_year = served_last_year | (
                had_week & ~has_new_history(person, period)
            )
        return where(began_earlier & served_last_year, 0, p.waiting_weeks)
