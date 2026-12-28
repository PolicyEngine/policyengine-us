from policyengine_us.model_api import *


class fl_ui_quarters_with_wages(Variable):
    documentation = """
    Number of calendar quarters in the base period in which the claimant
    had wages paid for insured work. Leave out a quarter whose only wages an
    earlier claim already used, as in fl_ui_base_period_wages. PolicyEngine
    cannot derive the number of quarters with wages from annual data, so this
    is a direct input rather than a computed value.
    """

    value_type = int
    entity = Person
    label = "Florida UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.FL
    reference = "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.111.html"
