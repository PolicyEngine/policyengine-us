from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)


class or_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Oregon UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html",
        "https://unemployment.oregon.gov/wba",
        "https://www.oregon.gov/employ/Businesses/Documents/Employer%20News%20Archived%20issues/Employer%20News%2006.11.2026.pdf#page=1",
    )

    def formula(person, period, parameters):
        bpw = max_(person("or_ui_base_period_wages", period), 0)

        def amount(tree):
            p = getattr(tree.gov.states, "or").oed.unemployment_insurance.wba
            # ORS 657.150(4)(d): discard cents, then apply the statutory bounds.
            return clip(
                np.floor(bpw * p.base_period_wages_rate), p.min_amount, p.max_amount
            )

        days = person("unemployment_insurance_filing_day", period)
        if not days.size:
            return amount(parameters(period))
        return read_at_dates(benefit_year_start_dates(days, period), parameters, amount)
