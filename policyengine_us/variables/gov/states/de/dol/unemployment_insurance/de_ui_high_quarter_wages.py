from policyengine_us.model_api import *


class de_ui_high_quarter_wages(Variable):
    """Wages paid in the calendar quarter of the claimant's base period in
    which wages were highest. 19 Del. C. § 3313(t) computes the weekly benefit
    amount from the wages paid in the 2 highest base-period quarters, so this
    input and de_ui_second_high_quarter_wages together supply that total. The
    base period is the first 4 of the last 5 completed calendar quarters
    before the benefit year (§ 3302(3)). PolicyEngine cannot derive quarterly
    wages from annual data, so this is a direct input rather than a computed
    value; populate it via test fixtures or a reform. It defaults to zero, so
    the program is inert in microsimulation until it is supplied.
    """

    value_type = float
    entity = Person
    label = "Delaware UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DE
    reference = (
        # 19 Del. C. § 3313(t), weekly benefit amount from the 2 highest quarters
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(3), base period
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        # 19 DE Admin. Code 1202 § 2.0, calendar quarter and wages paid in a quarter
        "https://regulations.delaware.gov/AdminCode/title19/1202",
    )
