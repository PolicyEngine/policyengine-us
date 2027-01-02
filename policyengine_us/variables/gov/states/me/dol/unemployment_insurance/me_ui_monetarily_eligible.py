from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start


class me_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Maine Unemployment Insurance"
    documentation = """
    Whether a claimant meets both wage tests of 26 M.R.S. § 1192-A(2)(F): the
    base-period minimums and, if paid benefits in an earlier benefit year, the
    test of pay earned in covered work since that year began
    (me_ui_meets_requalifying_test).
    The possible filing days determine the base-period test unless they disagree
    or the start day is missing, zero or past year-end, when January 1 governs.

    An entry replaces both tests. It settles two kinds of claims that the wages
    can't show:
    - § 1192-A(2)(F) counts certain workers' compensation as wages for the
      minimums, but the weekly benefit amount leaves it out. Enter true for a
      claimant who reaches the minimums only with it and who, if paid benefits in
      an earlier benefit year, meets the test for a later one. The weekly benefit
      amount still comes from the wages entered.
    - An employer's form for a week of partial unemployment can be accepted for
      good cause after the four weeks (Rules 12-172, ch. 3, § 2(D)(1)). If it was
      filed on or after June 1 and the wages miss the minimums that began that
      day, enter false.
    With several people in one simulation, enter it for each of them, because a
    blank then counts as false.
    """
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1192-A.html",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=3",
        # Rules 12-172, ch. 3, § 2(D)(1)
        "https://www.law.cornell.edu/regulations/maine/12-172-C-M-R-ch-3-SS-2",
    )

    def formula(person, period, parameters):
        high = claim_wages(person)("me_ui_high_quarter_wages", period)
        second = claim_wages(person)("me_ui_second_high_quarter_wages", period)
        total = claim_wages(person)("me_ui_base_period_wages", period)
        days = person("unemployment_insurance_benefit_year_start_day", period)

        def meets_minimums(tree, undated):
            p = tree.gov.states.me.dol.unemployment_insurance.eligibility
            return (
                (high >= p.two_quarter_wage_minimum)
                & (second >= p.two_quarter_wage_minimum)
                & (total >= p.base_period_wage_minimum)
            )

        meets = meets_at_start(
            person,
            period,
            parameters,
            "2023-06-01",
            meets_minimums,
            last_filing_day=34,
            filing_days=person("unemployment_insurance_filing_day", period),
            maximum="gov.states.me.dol.unemployment_insurance.wba.max_amount",
        )
        # The helper clips a future start to the last day of the period.
        future = days > period.size_in_days
        if future.any():
            meets = where(future, meets_minimums(parameters(period), True), meets)
        return meets & person("me_ui_meets_requalifying_test", period)
