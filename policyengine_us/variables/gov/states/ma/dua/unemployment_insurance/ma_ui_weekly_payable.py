from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dua.unemployment_insurance.ma_ui_weekly_benefit_amount import (
    ma_ui_average_weekly_wage,
)


class ma_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ma_ui_monetarily_eligible"
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151a/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151a/Section29",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance
        weekly_benefit = person("ma_ui_weekly_benefit_amount", period)
        earnings = person("ma_ui_gross_weekly_earnings", period)
        weekly_wage = ma_ui_average_weekly_wage(person, period, p.wba)

        # § 29(b) requires the disregard plus the benefit rate to be strictly
        # less than the average weekly wage. Express that limit in cents.
        disregard = min_(
            weekly_benefit * p.partial.disregard_rate,
            max_(weekly_wage - weekly_benefit - 0.01, 0),
        )
        partial_benefit = weekly_benefit - max_(earnings - disregard, 0)

        # § 1(r)(1) tests earnings after the disregard. Determine eligibility
        # before the § 29(b) rounding and the § 29(c) allowance.
        allowance = person("ma_ui_dependent_allowance", period)
        return where(partial_benefit > 0, np.floor(partial_benefit) + allowance, 0)
