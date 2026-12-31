from policyengine_us.model_api import *


class dc_ui_quarters_with_wages_after_removal(Variable):
    documentation = """
    Number of base-period quarters that still hold wages after D.C. Code
    § 51-107(c)(2) takes any away. The "Wages left" part of dc_ui says which
    wages to take out.

    Used only for a claimant who falls short of dc_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing, unless the total left is all of
    dc_ui_base_period_wages. If the law takes nothing away,
    enter the number in dc_ui_quarters_with_wages here too.

    A later year without its own value keeps the last number entered.

    Direct input; annual data cannot derive the number of quarters with wages.
    """

    value_type = int
    entity = Person
    label = (
        "District of Columbia UI quarters with wages left after the law removes some"
    )
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
