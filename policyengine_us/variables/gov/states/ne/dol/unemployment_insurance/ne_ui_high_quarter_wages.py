from policyengine_us.model_api import *


class ne_ui_high_quarter_wages(Variable):
    """Wages paid for insured work in the highest quarter of the base period. PolicyEngine cannot derive this weekly or base-period
    figure from annual data, so it is a direct input. It defaults to zero and
    must be supplied through a household calculator or other input source.
    """

    value_type = float
    entity = Person
    label = "Nebraska UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NE
    reference = ("https://nebraskalegislature.gov/laws/statutes.php?statute=48-624",)
