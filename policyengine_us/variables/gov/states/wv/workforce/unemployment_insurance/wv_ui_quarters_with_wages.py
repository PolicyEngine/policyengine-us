from policyengine_us.model_api import *


class wv_ui_quarters_with_wages(Variable):
    """Number of quarters in which the claimant earned wages in the base
    period that applies to the claim: the regular base period, or the
    alternative base period (the last four completed calendar quarters,
    W. Va. Code §21A-1A-5(b)) when the claimant is not eligible under the
    regular one. The caller determines which period applies, as for
    wv_ui_base_period_wages. Used for the requirement that wages be earned in
    more than one quarter of that period (§21A-6-1(5)). PolicyEngine cannot
    derive quarterly wages from annual data, so this is a direct input;
    populate it through test fixtures or the household calculator. It
    defaults to zero, so it is inert in microsimulation until supplied.
    """

    value_type = int
    entity = Person
    label = "West Virginia UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
        "https://code.wvlegislature.gov/21A-1A-5/",
    )
