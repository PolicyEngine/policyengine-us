from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    outside_family,
    parent_roles,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def parents_own_parent(person, period, child, parent):
    """Grandparents whom a child's parent names, and their spouses (MPP 82-820.3)."""
    unit = person.spm_unit.reference_entity.members_entity_id
    age = person("age", period)
    named = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, period):
        links = parent & ~child & (index >= 0) & (unit[index] == unit)
        links &= age[index] > age
        named[index[links]] = True
    # An own child whom no id names can be the child itself.
    spare = person("own_children_in_household", period) > linked_child_count(
        person, period
    )
    may_leave = ~child & ~spare & ~person("ca_tanf_parent_or_spouse", period)
    grandparent = named & may_leave
    # A grandparent's husband or wife isn't on the list of MPP 82-820.3 either.
    # Ages alone don't show a marriage.
    spouse = person("ssi_co_resident_spouse_index", period)
    married = (spouse >= 0) & grandparent[spouse] & (unit[spouse] == unit)
    married &= ~person.marital_unit("is_couple_inferred_from_ages", period)
    return grandparent | (married & may_leave)


class ca_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "California CalWORKs assistance unit member"
    documentation = (
        "Family members count unless they receive SSI/SSP or are grandparents "
        "identified by a child's parent (MPP 82-820.3). A parent's parent_1_id "
        "or parent_2_id matching the grandparent's person_id excludes that "
        "grandparent unless they are also a parent or parent's spouse or have "
        "an unaccounted-for own child in the household. The husband or wife of "
        "an excluded grandparent is excluded on the same terms. A shared marital "
        "unit shows the marriage, unless only their ages suggested it."
    )
    definition_period = YEAR
    default_value = True
    defined_for = StateCode.CA
    reference = (
        # PDF pages 16, 20
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        # Per MPP 82-832.1(d), a person who receives SSI/SSP is excluded from
        # the assistance unit by law, and per MPP 44-133.21 their aid payment
        # and income are left out of the AU's income and grant computation.
        # Reported receipt (receives_ssi) also excludes, covering people the
        # model computes as $0. The California state supplement covers
        # people paid SSP without a federal SSI payment.
        # NOTE: CalWORKs is computed annually, so an ssi or state supplement
        # amount in any month excludes the person for the whole year. A yearly
        # read of the monthly receives_ssi flag gives December alone.
        # MPP 44-101 treats a nonrecurring lump sum as property, and SSI spreads a
        # railroad lump sum over the year, so test receipt without the award.
        without_awards = without_railroad_lump_sums(person, period)
        receives_ssi = (without_awards("ssi", period) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        receives_ssp = without_awards("ca_state_supplement_person", period) > 0
        child, parent, _, _ = parent_roles(person, period, parameters)
        outside = outside_family(person, period, child, parent)
        outside |= parents_own_parent(person, period, child, parent)
        return ~(receives_ssi | receives_ssp | outside)
