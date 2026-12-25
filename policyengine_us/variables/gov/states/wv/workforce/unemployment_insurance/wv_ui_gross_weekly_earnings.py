from policyengine_us.model_api import *


class wv_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages other than bonuses payable for a claimed week from any source
    except accepted part-time employment (W. Va. Code §§ 21A-6-11 and
    21A-1A-27), such as pay for the week's hours.
    - Enter bonuses payable for the week, from any source, in
      wv_ui_weekly_bonus_payable.
    - Enter bonuses paid in the week in wv_ui_accepted_part_time_bonus_paid if
      the accepted part-time job pays them, and in wv_ui_weekly_bonus_paid
      otherwise.
    - Enter the accepted part-time job's other wages in
      wv_ui_accepted_part_time_wages.
    - Example: an employer paying $100 a week for hours worked plus a $100
      weekly incentive one week in arrears means $100 here, $100 in
      wv_ui_weekly_bonus_payable and $100 in wv_ui_weekly_bonus_paid.

    The model uses this input for the partial benefit reduction (§ 21A-6-11)
    and, for a claimant not separated from employment, the § 21A-1A-27(2) test
    of wages of at least $61 and less than the weekly benefit amount plus $60.

    The input holds a single weekly figure for the year, assumed the same in
    every claimed week, so describe a representative week. weeks_unemployed
    counts weeks of total or partial unemployment as § 21A-1A-27 defines them,
    including weeks that § 21A-6-10 post-table (b) (odd jobs, non-payrolled
    jobs and non-covered work) or § 21A-6-1d(g) (accepted part-time employment)
    pays.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero, meaning no
    such earnings.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI gross weekly earnings other than bonuses"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-6-11/",
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://code.wvlegislature.gov/21A-1A-28/",
        # PDF pages 9 (§21A-6-1d(g)) and 27 (§21A-6-10 post-table (b))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
    )
