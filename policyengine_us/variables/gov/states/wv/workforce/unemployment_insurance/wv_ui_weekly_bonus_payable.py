from policyengine_us.model_api import *


class wv_ui_weekly_bonus_payable(Variable):
    documentation = """
    Bonuses from any source payable for a claimed week, whenever they are paid.
    Wages include bonuses (W. Va. Code § 21A-1A-28(a)), and § 21A-1A-27 defines
    partial unemployment by the wages "payable" for the week. So the model
    counts these bonuses, with wv_ui_gross_weekly_earnings and
    wv_ui_accepted_part_time_wages, in the § 21A-1A-27(2) test for a claimant
    not separated from employment. The model's § 21A-6-11 deduction does not
    read this input; it counts each bonus in the week it is paid, through
    wv_ui_weekly_bonus_paid or wv_ui_accepted_part_time_bonus_paid.
    - Example: a $100 weekly incentive paid one week in arrears is payable for,
      and paid in, every representative week, so enter $100 here and $100 in
      the paid-bonus input for its source.
    - A one-time bonus paid in the week for earlier weeks goes only in a
      paid-bonus input.

    The input holds a single weekly figure for the year, assumed the same in
    every claimed week. For a claim that continues past January 1, enter the
    new year's amount even if it has not changed. Left out, it grows with
    incomes.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI bonus payable for the week"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://code.wvlegislature.gov/21A-1A-28/",
        # PDF pages 14-16 (opinion pages 12-14)
        "https://www.courtswv.gov/sites/default/pubfilesmnt/2023-12/14-0315.pdf#page=14",
    )
