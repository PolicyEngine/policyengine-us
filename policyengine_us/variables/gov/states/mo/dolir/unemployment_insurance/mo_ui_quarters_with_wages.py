from policyengine_us.model_api import *


class mo_ui_quarters_with_wages(Variable):
    documentation = """
    Number of quarters in the regular base period with covered wages, for the
    claim being modeled. mo_ui_base_period_wages says which quarters to use and
    which wages to enter or leave out: wages from before an earlier claim,
    assigned federal service, other states' wages, wages already used and
    severance pay. A later year without its own value keeps the last number
    entered, unless another person in the simulation has a value for that year:
    then a blank counts as zero, so enter the number again for everyone.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Missouri UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=288.030"
