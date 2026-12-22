from policyengine_us.model_api import *


class co_denver_property_tax_relief_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Denver property tax relief applicant or spouse"
    reference = "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=4"

    def formula(person, period, parameters):
        pays = (person("real_estate_taxes", period) > 0) | (person("rent", period) > 0)
        return where(
            person.spm_unit.any(pays),
            person.marital_unit.any(pays),
            person("is_tax_unit_head_or_spouse", period),
        )
