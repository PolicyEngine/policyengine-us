from policyengine_us.model_api import *


class ks_ui_quarters_with_wages_after_removal(Variable):
    documentation = """
    Number of base-period quarters that still hold wages after K.S.A. 44-705(e)
    takes some away. The "Wages left" part of ks_ui says which wages to take
    out.

    Used only for a claimant who falls short of ks_ui_meets_requalifying_test.
    Left at zero, it counts as blank. The model then works it out if the other
    entries settle what the claim pays, as ks_ui explains, and otherwise refuses the
    claim.

    A later year without its own value keeps the last number entered.

    Direct input; annual data cannot derive Kansas quarterly wage history.
    """

    value_type = int
    entity = Person
    label = "Kansas UI quarters with wages left after the law removes some"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )
