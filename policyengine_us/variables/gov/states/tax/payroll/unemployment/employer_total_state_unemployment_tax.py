from policyengine_us.model_api import *


class employer_total_state_unemployment_tax(Variable):
    value_type = float
    entity = Person
    label = "Employer total state unemployment tax"
    documentation = (
        "PolicyEngine applies the person's effective rate to the employer's "
        "total taxable wages. When the rate changes during the year, the total "
        "tax is an estimate if the person's wages are missing or do not "
        "represent the wages of the employer's workers. Without taxable wages "
        "for the person, PolicyEngine averages the quarterly rates to compute "
        "the default rate."
    )
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        rate = person("employer_state_unemployment_tax_rate", period)
        taxable_earnings = person(
            "employer_total_taxable_earnings_for_state_unemployment_tax", period
        )
        return rate * taxable_earnings
