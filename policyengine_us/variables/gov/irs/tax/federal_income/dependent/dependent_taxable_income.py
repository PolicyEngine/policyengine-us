from policyengine_us.model_api import *


class dependent_taxable_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent's federal taxable income"
    unit = USD
    documentation = (
        "Taxable income on a tax unit dependent's own federal income tax "
        "return: dependent_adjusted_gross_income less "
        "dependent_standard_deduction, floored at zero."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = "https://www.law.cornell.edu/uscode/text/26/63#b"

    def formula(person, period, parameters):
        agi = person("dependent_adjusted_gross_income", period)
        standard_deduction = person("dependent_standard_deduction", period)
        return max_(0, agi - standard_deduction)
