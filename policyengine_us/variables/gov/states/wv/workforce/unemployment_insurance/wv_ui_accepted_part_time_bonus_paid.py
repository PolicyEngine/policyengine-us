from policyengine_us.model_api import *


class wv_ui_accepted_part_time_bonus_paid(Variable):
    documentation = """
    Bonuses paid to the claimant in a claimed week by part-time employment the
    claimant accepted while receiving benefits (W. Va. Code § 21A-6-1d(g)),
    whatever week they are payable for. Wages include bonuses
    (§ 21A-1A-28(a)), so the model adds these to wv_ui_accepted_part_time_wages
    to test whether the job's wages "are less than his or her weekly benefit
    rate". From July 1, 2024, below the rate neither is deducted, and otherwise
    both are deducted under § 21A-6-11, each bonus once, in the week it is
    paid. Not settled: cases where assigning a bonus to the week it is payable
    for, instead of the week it is paid, would change whether the job
    qualifies, as a one-time bonus for earlier weeks can.

    Example: a job paying $100 a week for hours worked plus a $100 weekly
    incentive one week in arrears means $100 here, $100 in
    wv_ui_accepted_part_time_wages and $100 in wv_ui_weekly_bonus_payable. At a
    $317 rate the job's $200 is below the rate under either timing, and none of
    it is deducted.

    The input holds a single weekly figure for the year, assumed the same in
    every claimed week. For a claim that continues past January 1, enter the
    new year's amount even if it has not changed. Left out, it grows with
    incomes.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero.
    """

    # Candidate: us-wv:ui-part-time-employment-earnings-reduction
    value_type = float
    entity = Person
    label = "West Virginia UI weekly bonus paid by an accepted part-time job"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        # PDF pages 9 (§21A-6-1d(g)) and 27 (§21A-6-10 post-table (b))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
        "https://code.wvlegislature.gov/21A-6-11/",
        "https://code.wvlegislature.gov/21A-1A-28/",
    )
