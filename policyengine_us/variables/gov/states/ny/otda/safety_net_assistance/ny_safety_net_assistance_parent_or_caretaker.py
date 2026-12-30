from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class ny_safety_net_assistance_parent_or_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Parent or caretaker for New York Safety Net Assistance"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/SOS/158"

    def formula(person, period, parameters):
        child = person("age", period) < 18
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        married_to_head = marital_unit == person.tax_unit.max(
            where(head, marital_unit, -1)
        )
        caretaker = person.tax_unit.any(child) & (head | (spouse & married_to_head))
        dependent = person("is_tax_unit_dependent", period)
        pregnant = person("is_pregnant", period)
        return ~dependent & (
            pregnant | caretaker | is_parent_of_any(person, period, child)
        )
