from policyengine_us.model_api import *


class ks_ui_earnings_stopped(Variable):
    documentation = """
    Set true for a year when earlier weekly earnings stopped. This prevents
    earlier earnings from reducing that year's Kansas payments. An entry in
    ks_ui_gross_weekly_earnings for this year takes precedence. This flag
    does not carry into another year.
    """

    value_type = bool
    entity = Person
    label = "Kansas UI weekly earnings stopped this year"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
