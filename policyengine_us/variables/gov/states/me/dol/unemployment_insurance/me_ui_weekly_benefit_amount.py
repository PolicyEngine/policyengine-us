from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_dependent_allowance import filers
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start


class me_ui_weekly_benefit_amount(Variable):
    documentation = """
    26 M.R.S. § 1191(2) pays 1/22 of the average wages of the two highest
    base-period quarters, up to a maximum. The maximum is the one for "claimants
    requesting insured status determination", which changes each June 1. A claim
    with unemployment_insurance_benefit_year_start_day takes the maximum in force
    on that day and keeps it after January 1. These claims take the maximum of
    January 1 of the period:
    - A claim whose start day is blank, zero or after the end of the period.
    - A claim that can have been filed before or after a new maximum, unless
      unemployment_insurance_filing_day gives the actual date within 34 days
      of the start. An entered filing date determines the applicable maximum.
    - A claim that meets January 1's base-period minimums but misses those of
      some, though not all, possible filing days.
    The other filer's claim still takes the maximum of its own day. In the last
    two cases only the children's allowance of a couple stays as on January 1:
    every dependent below the age limits counts, and me_ui passes no allowance to
    the spouse, unless the inputs show that a claim from last year runs out of
    money this year. me_ui says which children count then.
    If every filing day rules out an otherwise qualifying claim, its displayed
    rate stays at January 1's amount without affecting the other filer.
    """

    value_type = float
    entity = Person
    label = "Maine UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.maine.gov/unemployment/claimsfaq/",
        # Rules 12-172, ch. 3, § 2(D)
        "https://www.law.cornell.edu/regulations/maine/12-172-C-M-R-ch-3-SS-2",
    )

    def formula(person, period, parameters):
        return claim_rate(person, period, parameters)[0]


def weekly_amount(person, period, p):
    two_quarter_average = (
        claim_wages(person)("me_ui_high_quarter_wages", period)
        + claim_wages(person)("me_ui_second_high_quarter_wages", period)
    ) / 2
    amount = np.floor(two_quarter_average / p.divisor)
    return min_(max_(amount, p.min_amount), p.max_amount)


def claim_rate(person, period, parameters):
    """Return each claim's weekly benefit amount, and whether its filing day or
    that of the other filer's claim keeps the result of January 1 for the
    children's allowance.
    """
    p = parameters(period).gov.states.me.dol.unemployment_insurance
    january = weekly_amount(person, period, p.wba)
    days = np.asarray(person("unemployment_insurance_benefit_year_start_day", period))
    if not days.any():
        return january, np.zeros(person.count, dtype=bool)
    high = claim_wages(person)("me_ui_high_quarter_wages", period)
    second = claim_wages(person)("me_ui_second_high_quarter_wages", period)
    total = claim_wages(person)("me_ui_base_period_wages", period)

    def meets_minimums(eligibility):
        return (
            (high >= eligibility.two_quarter_wage_minimum)
            & (second >= eligibility.two_quarter_wage_minimum)
            & (total >= eligibility.base_period_wage_minimum)
        )

    def rate_on_day(tree, undated):
        if undated:
            return np.full(person.count, np.nan)
        ui = tree.gov.states.me.dol.unemployment_insurance
        due_nothing = meets_minimums(p.eligibility) & ~meets_minimums(ui.eligibility)
        return where(due_nothing, 0, weekly_amount(person, period, ui.wba))

    # Zero agrees with zero across filing days. A mix of zero and a positive
    # rate returns NaN, just like two different positive rates.
    rate = meets_at_start(
        person,
        period,
        parameters,
        "2023-06-01",
        rate_on_day,
        # An employer's form for a week of partial unemployment counts as the
        # claim if it is "filed within 4 weeks from the week covered by such
        # claim" (Rules 12-172, ch. 3, § 2(D)): 34 days after the start.
        last_filing_day=34,
        filing_days=person("unemployment_insurance_filing_day", period),
        maximum="gov.states.me.dol.unemployment_insurance.wba.max_amount",
    )
    dated = (days != 0) & (days <= period.size_in_days)
    keeps_january = dated & np.isnan(rate)
    # The law sets the maximum claim by claim, so the other filer's claim doesn't
    # change it.
    own_rate = where(dated & ~keeps_january & (rate > 0), rate, january)
    filer = filers(person, period)
    claims_weeks = person("weeks_unemployed", period) > p.waiting_weeks
    couple_keeps = person.tax_unit.any(filer & claims_weeks & keeps_january)
    return own_rate, keeps_january | (filer & couple_keeps)
