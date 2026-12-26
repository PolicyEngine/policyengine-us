from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    yearly,
)


class nj_wfnj_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "New Jersey WFNJ countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = """
    Earnings after the disregard. Under 20 hours a week the disregard is lower.
    Wages without entered hours keep the higher one, so enter the weekly hours
    of every earner.
    """
    reference = (
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-8",
        # N.J.A.C. 10:90-3.8(b) and 10:90-3.19(a)7
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=95",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.wfnj.income
        gross_earned = yearly(person("tanf_gross_earned_income", period))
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
        # For the self-employed, (b)1 divides their profit by the federal
        # minimum wage. Beside wages, reported hours can include that work, so
        # the larger of the two numbers counts, not their sum.
        year = period.this_year
        business = person("self_employment_income_before_lsr", year)
        sstb = person("sstb_self_employment_income_before_lsr", year)
        profit = np.round(business.astype(np.float64), 2) + np.round(
            sstb.astype(np.float64), 2
        )
        # The model pays a pregnant woman without a child at home, whom the state
        # plan leaves out. This rule doesn't add to her grant.
        unit = person.spm_unit
        childless_pregnancy = unit.any(person("is_pregnant", year)) & ~unit.any(
            person("nj_wfnj_dependent_child", period)
        )
        profit = where(childless_pregnancy, 0, profit)
        only_self_employed = (profit > 0) & (
            person("employment_income_before_lsr", year) <= 0
        )
        reported_hours = person("weekly_hours_worked", year)
        minimum_wage = parameters(period).gov.dol.minimum_wage
        profit_hours = max_(profit, 0) / (WEEKS_IN_YEAR * minimum_wage)
        hours = where(
            only_self_employed, profit_hours, max_(reported_hours, profit_hours)
        )
        # Six decimals of an hour tell yearly profits a cent apart.
        part_time = (only_self_employed | (reported_hours > 0)) & (
            np.round(hours, 6) < p.part_time_disregard.hours
        )
        disregard_rate = where(
            part_time,
            min_(full_time_rate, where(month == 1, 1, p.part_time_disregard.rate)),
            full_time_rate,
        )
        exempt = person("nj_wfnj_exempt_student_earner", period)
        return where(exempt, 0, gross_earned * (1 - disregard_rate)) / MONTHS_IN_YEAR
