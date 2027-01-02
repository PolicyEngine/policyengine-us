from policyengine_us.model_api import *


class tax_exempt_disability_benefits_received(Variable):
    value_type = float
    entity = Person
    label = "tax-exempt disability benefits received"
    unit = USD
    definition_period = YEAR
    documentation = (
        "tax_exempt_disability_benefits, up to the disability_benefits the "
        "person received, of which it is a part. taxable_disability_benefits is "
        "the rest: an exempt part entered below zero raises it, and lowers this "
        "amount by as much."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s104/#a-3",
        "https://uscode.house.gov/us/usc/t26/s105/#a",
    )

    def formula(person, period, parameters):
        benefits = person("disability_benefits", period)
        exempt = person("tax_exempt_disability_benefits", period)
        return min_(exempt, max_(0, benefits))
