from policyengine_us.model_api import *


class in_is_exempt_separate_spouse(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Indiana separate-filer spouse eligible for the personal exemption"
    documentation = (
        "Indiana tells separate filers to list only a spouse without federal AGI. "
        "When spouse AGI is omitted, the model defaults to the return’s AGI. "
        "Treat that match as unknown and keep the allowance, even if the "
        "spouses actually have identical incomes."
    )
    reference = "https://www.in.gov/dor/files/ib117.pdf#page=2"
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        spouse_agi = tax_unit("spouse_separate_adjusted_gross_income", period)
        unknown = spouse_agi == tax_unit("adjusted_gross_income", period)
        return person("in_is_listed_separate_spouse", period) & (
            (spouse_agi == 0) | unknown
        )
