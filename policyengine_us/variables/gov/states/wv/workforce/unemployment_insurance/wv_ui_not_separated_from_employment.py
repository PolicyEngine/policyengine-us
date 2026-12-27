from policyengine_us.model_api import *


class wv_ui_not_separated_from_employment(Variable):
    documentation = """
    Whether the claimant has not been separated from employment and claims for
    weeks of reduced hours with a regular employer. Under W. Va. Code
    § 21A-1A-27(2), such a claimant is partially unemployed only in a week
    when, due to lack of full-time work, wages payable are at least $61 and
    less than the weekly benefit amount plus $60. In any other week the
    claimant is neither totally nor partially unemployed and receives no
    benefit.

    For a separated claimant (the default, false), the model deducts weekly
    earnings over $60 under § 21A-6-11 with no $61 minimum. Section 21A-6-10
    post-table (b) provides this for a totally unemployed claimant's earnings
    from an odd job, a non-payrolled job or work for a non-covered employer and
    for a bonus paid.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot tell from annual data whether a claimant remains attached to an
    employer.
    """

    value_type = bool
    entity = Person
    label = "West Virginia UI claimant not separated from employment"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-1A-27/",
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=27",
    )
