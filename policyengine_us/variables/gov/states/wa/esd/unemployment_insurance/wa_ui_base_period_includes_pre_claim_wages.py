from policyengine_us.model_api import *


class wa_ui_base_period_includes_pre_claim_wages(Variable):
    """Whether the new base year contains wages earned before the prior benefit year.

    PolicyEngine cannot reconstruct the prior benefit year or timing of wages
    from annual data, so this is a direct input.
    """

    value_type = bool
    entity = Person
    label = "Washington UI base period includes wages before the prior benefit year"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.030"
