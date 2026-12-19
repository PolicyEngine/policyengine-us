from policyengine_us.model_api import *


class wv_works_is_emancipated(Variable):
    value_type = bool
    entity = Person
    label = "Emancipated for West Virginia WORKS"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=337"
    defined_for = StateCode.WV
    documentation = (
        "Defaults to current marriage as recorded in marital and tax units. "
        "Supply emancipation status if it is known from a court order or a past marriage."
    )

    def formula(person, period, parameters):
        year = period.this_year
        spouse = person("is_tax_unit_spouse", year)
        married_head = person("is_tax_unit_head", year) & person.tax_unit.any(spouse)
        return (person.marital_unit.nb_persons() > 1) | spouse | married_head
