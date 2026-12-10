from policyengine_us.model_api import *


class wv_ui_gross_weekly_earnings(Variable):
    """Gross wages from any source payable for a claimed week (W. Va. Code
    §21A-6-11, §21A-1A-27), other than wages from accepted part-time
    employment, which go in wv_ui_accepted_part_time_wages. Wages include
    bonuses (§21A-1A-28(a)), so a bonus earned and payable for the claimed
    week goes here; a bonus paid in the week but earned or payable for
    earlier weeks goes in wv_ui_weekly_bonus_paid. Used for the partial
    benefit reduction (§21A-6-11) and, for a claimant not separated from
    employment, the §21A-1A-27(2) test of wages of at least $61 and less
    than the weekly benefit amount plus $60. weeks_unemployed counts weeks
    of total or partial unemployment as §21A-1A-27 defines them, including
    weeks that §21A-6-10 post-table (b) (odd jobs, non-payrolled jobs and
    non-covered work) or §21A-6-1d(g) (accepted part-time employment) pays,
    so this describes a representative such week. Stored at the annual
    definition period but holds a single WEEKLY figure, assumed the same in
    every claimed week. PolicyEngine cannot derive weekly earnings during a
    claim from annual data, so this is a direct input; populate it through
    test fixtures or the household calculator. It defaults to zero, so it
    is inert in microsimulation until supplied.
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
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://code.wvlegislature.gov/21A-1A-28/",
        # PDF pages 9 (§21A-6-1d(g)) and 27 (§21A-6-10 post-table (b))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=9",
    )
