from policyengine_us.model_api import *


class ks_ccap_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Caretaker subject to the Kansas CCAP activity test"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm4400.htm#4410"
    documentation = (
        "Set for members subject to the activity test when the Kansas CCAP "
        "case composition is known."
    )

    def formula(person, period, parameters):
        year = period.this_year
        adult_filer = (person("age_in_month", period) >= 18) & person(
            "is_tax_unit_head_or_spouse", year
        )
        return person("is_parent", year) | adult_filer
