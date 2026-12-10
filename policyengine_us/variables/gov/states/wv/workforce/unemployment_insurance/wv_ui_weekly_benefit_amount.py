from policyengine_us.model_api import *


class wv_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "West Virginia UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        # PDF pages 10-27: §21A-6-10(a), benefit table, and post-table (a)
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=10",
    )

    def formula(person, period, parameters):
        # §21A-6-10(a): the weekly rate is column (C) of the benefit table on
        # the line for the claimant's wage class, which column (B) sets from
        # base period wages. Base period wages of $62,650 or more get $662.
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance.wba
        base_period_wages = person("wv_ui_base_period_wages", period)
        return p.rate_table.calc(base_period_wages)
