from policyengine_us.model_api import *


class wv_ui_accepted_part_time_employment(Variable):
    """Whether the claimant's weekly earnings come from part-time employment
    accepted while receiving benefits, through an agency referral or
    otherwise. W. Va. Code §21A-6-1d(g) pays such a claimant without reduction
    for those wages when they are less than the weekly benefit rate.
    PolicyEngine cannot tell the source of earnings during a claim from annual
    data, so this is a direct input. It defaults to false, which applies the
    §21A-6-11 partial benefit reduction to all weekly earnings, as the agency's
    published guidance describes.
    """

    value_type = bool
    entity = Person
    label = "West Virginia UI claimant accepted part-time employment"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
    )
