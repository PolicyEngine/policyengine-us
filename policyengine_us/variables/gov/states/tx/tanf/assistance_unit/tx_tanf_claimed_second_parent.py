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
        "one of them a tax unit head or spouse. The claimed parent stays out "
        "if another head or spouse whom no such child names already counts "
        "as a parent. One parent ID alone cannot distinguish a second parent "
        "from another relative. This flag is false before 2010, when the "
        "model's Texas TANF age thresholds begin."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-104",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-220-tanf",
    )
    defined_for = StateCode.TX

    def formula_2010_01_01(person, period, parameters):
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

        # A-221 includes both legal parents. Avoid adding a third adult when
        # an unnamed head or spouse already counts in the certified group.
        named_parents = np.zeros(person.count, dtype=bool)
        named_parents[first[same_unit]] = True
        named_parents[second[same_unit]] = True
        included = person("tx_tanf_categorically_eligible_person", period) & ~person(
            "tx_tanf_outside_adult", period
        )
        another_adult = person.spm_unit.any(filer & included & ~named_parents)

        # A young dependent already counts as a child in the certified group.
        young = person("tx_tanf_age_eligible_child", period)
        return named & ~filer & ~young & ~another_adult
