from policyengine_us.model_api import *


def has_cohabiting_spouse_in_separate_tax_unit(tax_unit, period):
    person = tax_unit.members
    marital_unit = person.marital_unit
    is_head = person("is_tax_unit_head", period)
    units = person.tax_unit.reference_entity.members_entity_id
    homes = person.household.reference_entity.members_entity_id
    separate_returns = marital_unit.min(units) != marital_unit.max(units)
    return tax_unit.any(
        is_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(is_head) == 2)
        & separate_returns
        & (marital_unit.min(homes) == marital_unit.max(homes))
    )
