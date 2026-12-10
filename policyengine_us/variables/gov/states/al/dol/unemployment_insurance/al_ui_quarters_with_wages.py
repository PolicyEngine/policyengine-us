from policyengine_us.model_api import *


class al_ui_quarters_with_wages(Variable):
    """Direct input: number of regular-base-period calendar quarters with wages for insured work.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    Enter only the amount described here; the default of zero means unknown.
    """

    value_type = int
    entity = Person
    label = "Alabama UI quarters with wages"
    unit = "quarter"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL
