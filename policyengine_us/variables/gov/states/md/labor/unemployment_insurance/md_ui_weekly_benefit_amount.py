from policyengine_us.model_api import *


class md_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Maryland UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1",
        # PDF pages 1-18
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=1",
    )

    def formula_2012_03_04(person, period, parameters):
        p = parameters(period).gov.states.md.labor.unemployment_insurance
        high_quarter_wages = person("md_ui_high_quarter_wages", period)
        base_period_wages = person("md_ui_base_period_wages", period)
        quarters_with_wages = person("md_ui_quarters_with_wages", period)

        # Work at the cent precision of the schedule before assigning a line.
        high_quarter_wages = np.round(high_quarter_wages.astype(np.float64), 2)
        base_period_wages = np.round(base_period_wages.astype(np.float64), 2)

        # § 8-803(b): each $24 band adds $1, with the upper endpoint included.
        high_quarter_amount = min_(
            np.ceil(high_quarter_wages / p.wba.divisor), p.wba.max_amount
        )
        # § 8-802(2): column C is 1.5 times the upper endpoint of column A.
        # The open-ended top line has the same progression by its explicit
        # $15,480 qualifying wage amount.
        qualifying_wages_per_dollar = (
            p.wba.divisor * p.eligibility.min_total_wages_multiplier
        )
        wage_qualified_amount = np.floor(
            base_period_wages / qualifying_wages_per_dollar
        )
        weekly_amount = min_(high_quarter_amount, wage_qualified_amount)

        # § 8-803(a)(2): if the initial line fails, take the next qualifying
        # lower line within six lines of the initial assignment.
        within_schedule = weekly_amount >= p.wba.min_amount
        within_lower_lines = (
            high_quarter_amount - weekly_amount <= p.eligibility.max_lower_lines
        )
        meets_high_quarter_minimum = (
            high_quarter_wages >= p.eligibility.min_high_quarter_wages
        )
        meets_quarters_test = (
            quarters_with_wages >= p.eligibility.min_quarters_with_wages
        )
        return where(
            within_schedule
            & within_lower_lines
            & meets_high_quarter_minimum
            & meets_quarters_test,
            weekly_amount,
            0,
        )
