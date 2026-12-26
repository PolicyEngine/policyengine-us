from policyengine_us.model_api import *


class ks_ui_benefits_already_paid_reported(Variable):
    documentation = """
    What Kansas paid on the claim's benefit year before January 1 of this year,
    partial payments included. It has an effect only on a claim that began in an
    earlier year, with a negative
    unemployment_insurance_benefit_year_start_day. The default, -1, means not
    entered. Then ks_ui_benefits_already_paid uses the model's own Kansas benefit
    for the year before, if that year is entered and describes the same claim. An
    amount entered here, zero included, replaces that figure. Enter it for each
    year: it does not carry over.

    An amount above zero also shows that the claim served its waiting week. If
    neither this nor last year's inputs show that, the model takes a waiting week
    out of weeks_unemployed. So count that week in weeks_unemployed, even if the
    claim served it before January 1.
    """

    value_type = float
    entity = Person
    label = "Kansas UI paid on the claim before this year, as entered"
    unit = USD
    definition_period = YEAR
    # A total for the benefit year so far. default_uprating.py keeps it from
    # growing with incomes.
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook. A year's amount
        # is out of date the year after.
        return simulation.calculate(variable_name, period)
