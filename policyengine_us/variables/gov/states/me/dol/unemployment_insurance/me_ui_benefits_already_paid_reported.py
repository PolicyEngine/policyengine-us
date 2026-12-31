from policyengine_us.model_api import *


class me_ui_benefits_already_paid_reported(Variable):
    documentation = """
    Regular Maine unemployment benefits for the weeks of the claim's benefit
    year that ended before January 1. Leave out the dependents' allowances:
    they are paid on top of the maximum benefit amount (26 M.R.S. § 1191(4)).
    Count a week that ended before January 1 even if the state paid it later.
    Enter zero if no week was paid. The amount counts only for a claim from the
    year before, with a negative unemployment_insurance_benefit_year_start_day.
    The default, -1, means that no amount is entered (see
    me_ui_benefits_already_paid). Enter it for each year: it does not carry over.
    """

    value_type = float
    entity = Person
    label = "Maine UI regular benefits paid on the claim before this year, as entered"
    unit = USD
    definition_period = YEAR
    default_value = -1
    # A total since a past date. default_uprating.py keeps it from growing with
    # incomes.
    quantity_type = STOCK
    defined_for = StateCode.ME
    reference = "https://www.legislature.maine.gov/statutes/26/title26sec1191.html"

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook. The amount paid
        # by one January 1 is not the amount paid by the next.
        return simulation.calculate(variable_name, period)
