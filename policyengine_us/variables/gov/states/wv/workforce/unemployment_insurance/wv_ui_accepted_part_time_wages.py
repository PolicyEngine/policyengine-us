from policyengine_us.model_api import *


class wv_ui_accepted_part_time_wages(Variable):
    documentation = """
    Wages other than bonuses payable for a claimed week from part-time
    employment the claimant accepted while receiving benefits, through an
    agency referral or otherwise (W. Va. Code § 21A-6-1d(g)).
    - Enter that job's bonuses paid in the week in
      wv_ui_accepted_part_time_bonus_paid, bonuses payable for the week from
      any source in wv_ui_weekly_bonus_payable, and wages from other sources in
      wv_ui_gross_weekly_earnings.
    - Example: a job paying $100 a week for hours worked plus a $100 weekly
      incentive one week in arrears means $100 here, $100 in
      wv_ui_accepted_part_time_bonus_paid and $100 in
      wv_ui_weekly_bonus_payable.

    From July 1, 2024, wages from such a job that "are less than his or her
    weekly benefit rate" do not reduce the benefit. Wages include bonuses
    (§ 21A-1A-28(a)), so the model compares the rate with this input plus the
    job's bonuses paid in the week, the amounts it would deduct from the job
    under § 21A-6-11. Below the rate neither is deducted, and otherwise both
    are deducted like other earnings. Not settled: cases where assigning a
    bonus to the week it is payable for, instead of the week it is paid, would
    change whether the job qualifies, as a one-time bonus for earlier weeks
    can.

    The input holds a single weekly figure for the year, assumed the same in
    every claimed week. For a claim that continues past January 1, enter the
    new year's amount even if it has not changed. Left out, it grows with
    incomes.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It and
    wv_ui_accepted_part_time_bonus_paid default to zero. When both are zero,
    the usual § 21A-6-11 reduction applies to the deductible earnings entered
    in the other-source inputs, as the agency's published guidance describes.
    """

    # Candidate: us-wv:ui-part-time-employment-earnings-reduction
    value_type = float
    entity = Person
    label = "West Virginia UI weekly accepted part-time wages other than bonuses"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
        "https://code.wvlegislature.gov/21A-6-1D/",
        "https://code.wvlegislature.gov/21A-1A-28/",
    )
