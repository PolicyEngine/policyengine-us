from policyengine_us.model_api import *


class fl_ui_high_quarter_wages(Variable):
    documentation = """
    Wages paid for insured work in the highest-wage calendar quarter of the
    base period. Leave out wages that an earlier claim already used, as in
    fl_ui_base_period_wages. PolicyEngine cannot derive quarterly wages from
    annual data, so this is a direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Florida UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.FL
    reference = "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.111.html"
