from policyengine_us.model_api import *


class wv_ui_gross_weekly_earnings(Variable):
    """Gross wages, from any source, or bonus payable for a claimed week of
    partial unemployment, used for the partial benefit reduction (W. Va. Code
    §21A-6-11) and the part-time employment rule (§21A-6-1d(g)). Stored at
    the annual definition period but holds a single WEEKLY figure, assumed
    the same in every claimed week. PolicyEngine cannot derive weekly earnings
    during a claim from annual data, so this is a direct input; populate it
    through test fixtures or the household calculator. It defaults to zero, so
    it is inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-6-11/",
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=27",
    )
