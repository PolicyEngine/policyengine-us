from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dua.unemployment_insurance.ma_ui_benefit_year_start_day import (
    ma_ui_claim_dates,
)


def ma_ui_average_weekly_wage(person, period, wba):
    """Compute the average weekly wage under M.G.L. c. 151A, § 1(w)."""
    high_quarter = person("ma_ui_high_quarter_wages", period)
    second_high_quarter = person("ma_ui_second_high_quarter_wages", period)
    wage_quarters = person("ma_ui_quarters_with_wages", period)
    return np.ceil(
        where(
            wage_quarters <= wba.high_quarter_only_max_quarters,
            high_quarter / wba.one_quarter_divisor,
            (high_quarter + second_high_quarter) / wba.two_quarter_divisor,
        )
    )


class ma_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151a/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151a/Section29",
        # PDF pages 16-17
        "https://oui.doleta.gov/unemploy/pdf/approved_applications/MA2-3.pdf#page=16",
        "https://www.mass.gov/memorandum/pm-202601-new-maximum-weekly-ui-benefit-amount",
    )

    def formula_2026(person, period, parameters):
        wba = parameters(period).gov.states.ma.dua.unemployment_insurance.wba
        weekly_wage = ma_ui_average_weekly_wage(person, period, wba)
        high_quarter = person("ma_ui_high_quarter_wages", period)

        benefit = where(
            weekly_wage <= wba.low_wage_threshold,
            wba.low_wage_table.calc(high_quarter),
            np.floor(weekly_wage * wba.replacement_rate),
        )

        maximum = wba.max_amount
        for mask, claim_date in ma_ui_claim_dates(person, period):
            claim_wba = parameters(
                claim_date
            ).gov.states.ma.dua.unemployment_insurance.wba
            maximum = where(mask, claim_wba.max_amount, maximum)
        return min_(benefit, maximum)
