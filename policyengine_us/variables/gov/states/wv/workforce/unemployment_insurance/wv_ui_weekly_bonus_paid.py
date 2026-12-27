from policyengine_us.model_api import *


class wv_ui_weekly_bonus_paid(Variable):
    documentation = """
    Bonuses paid to the claimant in a claimed week by any source except
    accepted part-time employment, whatever week they are payable for. W. Va.
    Code § 21A-6-11 deducts "that part of wages from any source payable or
    bonus paid to him with respect to such week which is in excess of $60", and
    the benefit table's note (b) pays a totally unemployed claimant who "is
    paid a bonus in any benefit week" under § 21A-6-11. So the model deducts
    each bonus once, in the week it is paid. The § 21A-1A-27(2) test turns on
    wages "payable" rather than "whether the claimant has, in fact, been paid"
    (No. 14-0315, W. Va. 2015). For it, enter bonuses payable for the week in
    wv_ui_weekly_bonus_payable.
    - Example: an employer's $100 weekly incentive paid one week in arrears is
      paid in, and payable for, every representative week, so enter $100 here
      and $100 in wv_ui_weekly_bonus_payable.
    - A one-time bonus paid in the week for earlier weeks goes here only.
    - Bonuses from an accepted part-time job go in
      wv_ui_accepted_part_time_bonus_paid.

    The input holds a single weekly figure for the year, assumed the same in
    every claimed week. For a claim that continues past January 1, enter the
    new year's amount even if it has not changed. Left out, it grows with
    incomes.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI weekly bonus paid from other sources"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-6-11/",
        # PDF page 27 (§21A-6-10 post-table (b))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=27",
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://code.wvlegislature.gov/21A-1A-28/",
        # PDF pages 14-16 (opinion pages 12-14)
        "https://www.courtswv.gov/sites/default/pubfilesmnt/2023-12/14-0315.pdf#page=14",
    )
