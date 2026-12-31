from policyengine_us.model_api import *


class ks_ui_weeks_already_paid_reported(Variable):
    documentation = """
    Weeks Kansas paid on this continuing claim before January 1, including
    partial weeks and excluding the unpaid waiting week. Enter this year's
    count with ks_ui_benefits_already_paid_reported or last year's ks_ui
    and matching start. A count alone cannot establish dollars. The default
    of -1 leaves the count to the model. Enter it anew each year.
    """

    value_type = int
    entity = Person
    label = "Kansas UI weeks paid before this year, as entered"
    unit = "week"
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
