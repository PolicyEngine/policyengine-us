from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_outside_case,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


class nh_fanf_ssi_counts(Variable):
    value_type = bool
    entity = Person
    label = "SSI counts toward New Hampshire FANF income"
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        # RSA 167:79 II and He-W 652.03(a), 654.04(c)-(d).
        year = period.this_year
        home = person.spm_unit
        child = person("nh_fanf_dependent_child", period)
        children = home.sum(child)
        age = person("age", year)
        own = person("own_children_in_household", year)
        first, second = co_resident_parent_indices(person, year)
        index = np.arange(person.count)
        linked = np.zeros(person.count, dtype=bool)
        younger = np.zeros(person.count, dtype=int)
        younger_child = np.zeros(person.count, dtype=bool)
        plausible = np.ones(person.count, dtype=bool)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        same_couple = np.ones(person.count, dtype=bool)
        # The age gaps approximate relationships, not statutory limits.
        for member in group_member_indices(home):
            here = member >= 0
            linked |= (
                here
                & child[member]
                & ((first[member] == index) | (second[member] == index))
            )
            gap = age - age[member]
            younger += here & (gap >= 12)
            younger_child |= here & child[member] & (gap >= 12)
            plausible &= ~(here & child[member]) | (
                (gap >= 12) & (gap <= 45) & (tax_unit == tax_unit[member])
            )
            same_couple &= ~(here & ~child[member]) | (
                marital_unit == marital_unit[member]
            )

        # A smaller count could refer only to a grown child in the home.
        counted = (own >= 1) & (own >= younger)
        deferred = np.zeros(person.count, dtype=bool)
        if period.start >= (2017, 7, 1):
            # A named grown parent can explain the grandparent's count
            # even below the age-gap proxy. Keep it for unlinked minors.
            grown = person("is_adult", year) & ~child
            unlinked = ~grown & (first < 0) & (second < 0)
            grown_children = linked_child_count(person, year, grown & linked)
            deferred = counted & ~home.any(unlinked) & (own <= grown_children)
            counted &= ~deferred
        unknown = ~home.any(child & has_parent_ids(person, year)) & ~home.any(own > 0)
        spouse = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
            "is_couple_inferred_from_ages", year
        )
        grandparent = person("is_grandparent_raising_grandchild", year) | person(
            "is_grandparent_of_filer_or_spouse", year
        )
        inferred = (
            unknown
            & (home.sum(~child) == 1 + spouse)
            & same_couple
            & ~home.any(~child & (grandparent | ~plausible))
        )
        p = parameters(period).gov.states.nh.dhhs.fanf.dependent_child
        adult = person("age_in_month", period) >= p.non_student_age_limit
        # RSA 167:79 II includes parents of any age. Under He-W 654.04(d),
        # exclude a minor's SSI when an older relative can support them.
        older_relative = home.max(age) >= age + 12
        minor_parent = ~older_relative & (linked | ((own > 0) & younger_child))
        # RSA 167:79 II includes resident stepparents. Only entered
        # parent evidence can extend to the other adult in a marriage.
        evidenced = adult & ~child & (linked | counted)
        marriage = person.marital_unit
        unit = home.reference_entity.members_entity_id
        household = person.household.reference_entity.members_entity_id
        resident_spouse = (
            spouse
            & marriage.any(evidenced)
            & (marriage.min(unit) == marriage.max(unit))
            & (marriage.min(household) == marriage.max(household))
        )
        adult_parent = where(
            children > 0,
            linked | counted | resident_spouse | inferred,
            person("is_pregnant", year),
        )
        counts = ~child & where(adult, adult_parent, minor_parent)
        if np.any(deferred):
            # Pass provisional SSI membership to avoid a circular lookup.
            # Keep the earlier SSI count if the standard still includes them.
            outside = fanf_outside_case(person, period, counts)
            counts |= deferred & adult & ~child & ~outside
        return counts
