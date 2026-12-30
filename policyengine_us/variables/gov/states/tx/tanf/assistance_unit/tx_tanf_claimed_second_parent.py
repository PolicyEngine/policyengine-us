from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class tx_tanf_claimed_second_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Second parent claimed as a dependent for Texas TANF"
    documentation = (
        "An eligible child must name both parents in the same SPM unit, "
        "including a tax unit head or spouse. A single link or a count of "
        "children cannot distinguish a second parent from another relative."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-104"
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        child = person("tx_tanf_eligible_child", period)
        unit = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, period)
        linked = child & (first >= 0) & (second >= 0)
        first, second = first[linked], second[linked]
        same_unit = (unit[first] == unit[linked]) & (unit[second] == unit[linked])

        named = np.zeros(person.count, dtype=bool)
        named[first[same_unit & filer[second]]] = True
        named[second[same_unit & filer[first]]] = True

        # A young dependent already counts as a child in the certified group.
        return named & ~filer & ~person("tx_tanf_age_eligible_child", period)
