from policyengine_us.model_api import *


class nj_wfnj_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "New Jersey WFNJ countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-8"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj.income
        gross_earned = person("tanf_gross_earned_income", period)
        month = period.start.month

        # Calendar month proxy for enrollment months .
        # N.J.A.C. 10:90-3.8 provides tiered disregards based on months enrolled.
        # Use calendar months as a proxy:
        # - January (month 1): 100% disregard
        # - February-July (months 2-7): 75% disregard
        # - August-December (months 8-12): 50% disregard
        full_time_rate = p.earned_income_disregard.calc(month)
        # N.J.A.C. 10:90-3.8(b): under 20 hours a week, the 50% rate applies
        # after the first month. Earnings without hours keep the higher rate.
        hours = person("weekly_hours_worked", period.this_year)
        part_time = (hours > 0) & (hours < p.part_time_disregard.hours)
        disregard_rate = where(
            part_time,
            min_(full_time_rate, where(month == 1, 1, p.part_time_disregard.rate)),
            full_time_rate,
        )
        return gross_earned * (1 - disregard_rate)
