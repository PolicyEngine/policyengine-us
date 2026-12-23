from policyengine_us.model_api import *


class ks_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period quarters in which wages for insured work were paid,
    for the claim being modeled. ks_ui_base_period_wages says which quarters
    and which wages to use, assigned federal service included, and when to take
    out wages earned before an earlier claim. After taking them out, count only
    the quarters that still hold wages.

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
