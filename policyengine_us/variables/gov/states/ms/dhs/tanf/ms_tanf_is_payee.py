from policyengine_us.model_api import *


class ms_tanf_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF payee"
    documentation = (
        "Monthly payee status. When unavailable, infer payee status for a "
        "parent who heads the household or has no adult in the assistance unit."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=469"

    def formula(person, period, parameters):
        year = period.this_year
        parent = person("is_parent", year)
        head = person("is_household_head", year)
        adult_member = person("is_adult", year) & person(
            "ms_tanf_is_assistance_unit_member", period
        )
        return parent & (head | ~person.spm_unit.any(adult_member))
