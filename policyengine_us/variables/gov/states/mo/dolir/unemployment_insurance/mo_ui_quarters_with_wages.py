from policyengine_us.model_api import *


class mo_ui_quarters_with_wages(Variable):
    """Number of quarters in the regular base period with covered wages.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Missouri UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=288.030"
