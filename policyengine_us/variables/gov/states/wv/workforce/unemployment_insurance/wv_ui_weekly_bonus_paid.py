from policyengine_us.model_api import *


class wv_ui_weekly_bonus_paid(Variable):
    """A bonus paid to the claimant in a claimed week but earned or payable
    for earlier weeks. W. Va. Code §21A-6-11 deducts "that part of wages
    from any source payable or bonus paid to him with respect to such week
    which is in excess of $60", and the benefit table's note (b) pays a
    totally unemployed claimant who "is paid a bonus in any benefit week"
    under §21A-6-11, so the model deducts such a bonus in the week it is
    paid. It is not wages payable for the claimed week, which
    §21A-1A-27 uses to define unemployment; Myers v. Outdoor Express
    (W. Va. 2015) reads that section as turning on wages "payable" to the
    claimant "rather than whether the claimant has, in fact, been paid". The
    model therefore leaves this bonus out of the §21A-1A-27(2) test for a
    claimant not separated from employment. A bonus earned and payable for
    the claimed week is wages for that week (§21A-1A-28(a)) and goes in
    wv_ui_gross_weekly_earnings or wv_ui_accepted_part_time_wages instead.
    Stored at the annual definition period but holds a single WEEKLY figure,
    assumed the same in every claimed week. PolicyEngine cannot derive bonus
    payments during a claim from annual data, so this is a direct input;
    populate it through test fixtures or the household calculator. It
    defaults to zero.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI weekly bonus paid for earlier weeks"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-6-11/",
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://code.wvlegislature.gov/21A-1A-28/",
        # PDF pages 14-16 (opinion pages 12-14)
        "https://www.courtswv.gov/sites/default/pubfilesmnt/2023-12/14-0315.pdf#page=14",
    )
