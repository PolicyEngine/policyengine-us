from policyengine_us.model_api import *


class wv_ui_accepted_part_time_wages(Variable):
    """Wages payable for a claimed week from part-time employment the
    claimant accepted while receiving benefits, through an agency referral or
    otherwise (W. Va. Code §21A-6-1d(g)), including that job's bonuses and
    other pay for the week: wages are "all remuneration for personal
    service", bonuses included (§21A-1A-28(a)). From July 1, 2024, wages
    from such a job that are less than the weekly benefit rate do not reduce
    the benefit; wages of at least the rate are deducted under §21A-6-11
    like other earnings. Enter wages payable from any other source in
    wv_ui_gross_weekly_earnings and a bonus paid for earlier weeks in
    wv_ui_weekly_bonus_paid. Stored at the annual definition period but
    holds a single WEEKLY figure, assumed the same in every claimed week.
    PolicyEngine cannot tell the source of earnings during a claim from
    annual data, so this is a direct input; populate it through test
    fixtures or the household calculator. It defaults to zero, which applies
    the §21A-6-11 reduction to all weekly earnings, as the agency's published
    guidance describes.
    """

    # Candidate: us-wv:ui-part-time-employment-earnings-reduction
    value_type = float
    entity = Person
    label = "West Virginia UI weekly wages from accepted part-time employment"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
        "https://code.wvlegislature.gov/21A-6-1D/",
        "https://code.wvlegislature.gov/21A-1A-28/",
    )
