from policyengine_us.model_api import *


class wv_ui_base_period_wages(Variable):
    """All wages paid to the claimant in the base period that applies to the
    claim (W. Va. Code §21A-1A-7): the regular base period, the first four of
    the last five completed calendar quarters before the benefit year
    (§21A-1A-5(a)), or, when the claimant is not eligible under the regular
    base period, the alternative base period, the last four completed
    calendar quarters (§21A-1A-5(b), §21A-6-1(5)). The caller determines
    which period applies and enters that period's wages here and its
    quarters with wages in wv_ui_quarters_with_wages; the model does not
    compare the two periods. For benefit purposes all remuneration counts,
    not only wages up to the taxable wage base (§21A-1A-28(b)(1)). Used for
    the $2,200 monetary test (§21A-6-1(5)) and to find the wage class in the
    §21A-6-10 benefit table, which the model reads from the same period's
    wages. PolicyEngine cannot derive base period wages from annual data, so
    this is a direct input; populate it through test fixtures or the
    household calculator. It defaults to zero, so it is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-1A-5/",
        "https://code.wvlegislature.gov/21A-1A-7/",
        # W. Va. Code §21A-1A-5 and §21A-1A-7 (SB 246, 2009)
        "https://www.wvlegislature.gov/Bill_Text_HTML/2009_SESSIONS/RS/Bills/SB246%20SUB1%20enr.htm",
        # PDF pages 2-3 (§21A-1A-28), 6 (§21A-6-1(5)), 10 (§21A-6-10(a))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=2",
    )
