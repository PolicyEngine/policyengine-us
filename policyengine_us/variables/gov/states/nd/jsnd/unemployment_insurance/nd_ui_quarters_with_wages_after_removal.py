from policyengine_us.model_api import *


class nd_ui_quarters_with_wages_after_removal(Variable):
    documentation = """
    Number of base-period quarters that still hold wages after N.D.C.C.
    § 52-06-04(2) takes any away. The "Wages left" part of nd_ui says which
    wages to take out.

    Used only for a claimant who falls short of nd_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing, unless the total left is all of
    nd_ui_base_period_wages. If the law takes nothing away,
    enter the number in nd_ui_quarters_with_wages here too.

    A later year without its own value keeps the last number entered.

    Direct input; annual data cannot derive North Dakota base-period quarters.
    """

    value_type = int
    entity = Person
    label = "North Dakota UI quarters with wages left after the law removes any"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = (
        # Base period and wages, then the weekly benefit amount and the removal
        "https://ndlegis.gov/cencode/t52c01.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
    )
