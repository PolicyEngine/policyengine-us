from policyengine_us.model_api import *


class ks_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period quarters in which wages for insured work were paid,
    for the claim being modeled. ks_ui_base_period_wages says which quarters
    and which wages to use, assigned federal service included. Count all the
    wages here, even those the law may take away because of an earlier claim.
    What is left after that goes in ks_ui_quarters_with_wages_after_removal.

    A later year without its own value keeps the last number entered.

    Direct input; annual data cannot derive Kansas quarterly wage history.
    """

    value_type = int
    entity = Person
    label = "Kansas UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html"
