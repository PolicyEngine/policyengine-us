from policyengine_us.model_api import *


class la_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period quarters with wages, under the rules in
    la_ui_base_period_wages. No Louisiana formula reads this number. It is a
    direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Louisiana UI number of base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA
