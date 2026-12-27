from policyengine_us.model_api import *


class wv_ui_weekly_benefit_amount(Variable):
    documentation = """
    Weekly benefit rate from the benefit table (W. Va. Code § 21A-6-10(a)),
    looked up from the wages of the base period that applies to the claim.

    A YEAR run reads the table in force on January 1 of the year. For 2024 that
    is WorkForce West Virginia's May 2023 table (Rev. 5.23), which the
    parameter dates January 1, 2024 because it prints no effective date. The
    SB 841 table, effective July 1, 2024, applies from 2025. The May 2023 table
    matches, row for row, the encoded July 2024 table, which follows the agency
    tables in three SB 841 rows that the act prints differently (the notes in
    rate_table.yaml list them). The parameter holds no table before 2024, so
    the model covers 2024 onward.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        # PDF pages 10-27: §21A-6-10(a), benefit table, and post-table (a)
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=10",
        "https://workforcewv.org/wp-content/uploads/2024/07/Benefit-Rate-Table-Rev.-5.23.pdf",
    )

    def formula(person, period, parameters):
        # §21A-6-10(a): the weekly rate is column (C) of the benefit table on
        # the line for the claimant's wage class, which column (B) sets from
        # base period wages. Base period wages of $62,650 or more get $662.
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance.wba
        base_period_wages = person("wv_ui_base_period_wages", period)
        return p.rate_table.calc(base_period_wages)
