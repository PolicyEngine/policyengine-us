from policyengine_us.model_api import *


class nd_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period quarters in which wages for insured work were paid,
    for the claim being modeled. nd_ui_base_period_wages says which quarters
    and which wages to use. Count all the wages here, even those the law may
    take away because of an earlier claim. What is left after that goes in
    nd_ui_quarters_with_wages_after_removal.

    A later year without its own value keeps the last number entered.

    Direct input; annual data cannot derive North Dakota quarterly wages.
    """

    value_type = int
    entity = Person
    label = "North Dakota UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/cencode/t52c01.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
    )
