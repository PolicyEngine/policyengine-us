from policyengine_us.model_api import *


class dependent_tax_exempt_social_security(Variable):
    value_type = float
    entity = Person
    label = "Dependent's tax-exempt Social Security"
    unit = USD
    documentation = (
        "The dependent's Social Security benefits left out of their own AGI. "
        "Form 8962 Worksheet 1-2 adds this amount back for dependents who "
        "must file. Net repayments add zero."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8"

    def formula(person, period, parameters):
        benefits = person("social_security", period)
        return max_(0, benefits - person("dependent_taxable_social_security", period))
