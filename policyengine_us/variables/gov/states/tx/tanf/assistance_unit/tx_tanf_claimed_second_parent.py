from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
)


class tx_tanf_claimed_second_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Second parent claimed as a dependent for Texas TANF"
    documentation = (
        "An eligible child can name both parents in the same SPM unit, "
        "one of them a tax unit head or spouse. If only the head is named, "
        "both adults on the return must report children and be too close "
        "in age to be parent and child, with no third adult in the unit. "
        "The claimed parent stays out "
        "if another head or spouse whom no such child names already counts "
        "as a parent. This flag is false before 2010, when the "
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
        left, right = co_resident_parent_indices(person, period)
        linked = child & (left >= 0) & (right >= 0)
        first, second = left[linked], right[linked]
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
        # A-221 includes the second parent even when claimed as a dependent.
        # Inspect the raw slots too: an absent parent's ID isn't a blank.
        year = period.this_year
        first_id = person("parent_1_id", year)
        second_id = person("parent_2_id", year)
        one_id = (first_id != 0) ^ (second_id != 0)
        head = max_(left, right)
        dependent = person("is_tax_unit_dependent", year) & ~young & ~filer
        other = person.spm_unit.max(
            where(dependent, np.arange(person.count), -1)
        ).astype(int)
        returns = person.tax_unit.reference_entity.members_entity_id
        age = person("age", year)
        counts = person("own_children_in_household", year)
        # Either adult could be counting the other if a generation apart.
        pair = (
            child
            & one_id
            & (head >= 0)
            & person("is_tax_unit_head", year)[head]
            & (unit[head] == unit)
            & (other >= 0)
            & (person.spm_unit.sum(~young) == 2)
            & (returns[head] == returns)
            & (returns[other] == returns)
            & (counts[head] > 0)
            & (counts[other] > 0)
            & (age[other] - age >= PARENT_AGE_GAP)
            & (abs(age[head] - age[other]) < PARENT_AGE_GAP)
            & (left[head] != other)
            & (right[head] != other)
            & (left[other] != head)
            & (right[other] != head)
        )
        inferred = np.zeros(person.count, dtype=bool)
        inferred[other[pair]] = True
        return (named & ~filer & ~young & ~another_adult) | inferred
