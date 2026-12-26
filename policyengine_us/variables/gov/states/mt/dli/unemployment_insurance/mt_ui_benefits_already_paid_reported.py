from policyengine_us.model_api import *


class mt_ui_benefits_already_paid_reported(Variable):
    documentation = """
    What Montana paid on the claim's benefit year before January 1 of this
    year, partial payments included. It has an effect only on a claim that
    began in an earlier year, with a negative
    unemployment_insurance_benefit_year_start_day. The default, -1, means not
    entered. Then mt_ui_benefits_already_paid uses the model's own Montana
    benefit for the year before, if that year is entered and describes the same
    claim. An amount entered here, zero included, replaces that figure. Enter it
    for each year: it does not carry over. An amount above zero for last year, with
    last year's start day blank, shows that last year describes an older claim.
    """

    value_type = float
    entity = Person
    label = "Montana UI paid on the claim before this year, as entered"
    unit = USD
    definition_period = YEAR
    # A total for the benefit year so far. default_uprating.py keeps it from
    # growing with incomes.
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.MT
    reference = "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html"

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook. A year's amount
        # is out of date the year after.
        return simulation.calculate(variable_name, period)
