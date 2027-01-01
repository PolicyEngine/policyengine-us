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

    An amount above zero also shows that the claim served its waiting week. Zero
    does not. If last year's inputs don't show it either, ks_ui says what the claim
    gets.

    Enter ks_ui_weeks_already_paid_reported for this year too when the
    paid count is known. A count alone cannot establish a partial payment.
    The amount alone shows only the fewest weeks that can have paid it. After partial
    payments, more of the claim's weeks are used up. ks_ui_weeks_already_paid says how
    last year's inputs show the number, if that year's start day is entered. To settle
    it, enter last year's start day, weeks_unemployed and ks_ui_gross_weekly_earnings.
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
