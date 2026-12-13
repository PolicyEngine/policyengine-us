from policyengine_us.model_api import *


class de_ui_base_period_wages(Variable):
    """Total wages paid to the claimant in the base period, the first 4 of the
    last 5 completed calendar quarters before the benefit year (19 Del. C.
    § 3302(3)). Used in the monetary eligibility test of § 3315(6)a. and the
    maximum benefit amount of § 3313(o). Base-period wages include the wages
    of the 2 highest quarters, so this figure should be at least the sum of
    de_ui_high_quarter_wages and de_ui_second_high_quarter_wages.
    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate it via test fixtures
    or a reform. It defaults to zero, so the program is inert in
    microsimulation until it is supplied.
    """

    value_type = float
    entity = Person
    label = "Delaware UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DE
    reference = (
        # 19 Del. C. §§ 3313(o) and 3315(6)a.
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(3), base period
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
    )
