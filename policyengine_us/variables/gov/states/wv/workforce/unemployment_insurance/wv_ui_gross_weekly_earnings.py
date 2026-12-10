from policyengine_us.model_api import *


class wv_ui_gross_weekly_earnings(Variable):
    """Gross wages other than bonuses payable for a claimed week from any
    source except accepted part-time employment (W. Va. Code §21A-6-11,
    §21A-1A-27), such as pay for the week's hours. Enter bonuses payable for
    the week, from any source, in wv_ui_weekly_bonus_payable. Enter bonuses
    paid in the week in wv_ui_accepted_part_time_bonus_paid if the accepted
    part-time job pays them and in wv_ui_weekly_bonus_paid otherwise. Enter
    the accepted part-time job's other wages in
    wv_ui_accepted_part_time_wages. Example: an
    employer paying $100 a week for hours worked plus a $100 weekly incentive
    one week in arrears means $100 here, $100 in wv_ui_weekly_bonus_payable
    and $100 in wv_ui_weekly_bonus_paid. Used for the partial benefit
    reduction (§21A-6-11) and, for a claimant not separated from employment,
    the §21A-1A-27(2) test of wages of at least $61 and less than the weekly
    benefit amount plus $60. weeks_unemployed counts weeks of total or partial
    unemployment as §21A-1A-27 defines them, including weeks that §21A-6-10
    post-table (b) (odd jobs, non-payrolled jobs and non-covered work) or
    §21A-6-1d(g) (accepted part-time employment) pays, so this describes a
    representative such week. Stored at the annual definition period but
    holds a single WEEKLY figure, assumed the same in every claimed week.
    PolicyEngine cannot derive weekly earnings during a claim from annual
    data, so this is a direct input; populate it through test fixtures or the
    household calculator. It defaults to zero, so it is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI gross weekly earnings other than bonuses"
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
