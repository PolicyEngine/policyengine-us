from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    linked_child_count,
)


class de_poc_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware Purchase of Care based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/11003.shtml",
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=17",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Employment (DSSM 11003)
        has_employment = (person("employment_income", period) > 0) | (
            add(
                person,
                period,
                ["self_employment_income", "sstb_self_employment_income"],
            )
            > 0
        )
        # Education / training (DSSM 11003)
        is_student = person("is_full_time_student", period.this_year)
        # DSSM 11003.8 E and 11003.7.8 recognize a parent's special need.
        year = period.this_year
        # Disability alone does not establish a filer's need for care.
        # Retain the existing disability treatment for claimed parents.
        incapable = person("is_incapable_of_self_care", year)
        special_need = incapable | (~is_head_or_spouse & person("is_disabled", year))
        relies_on_care = is_head_or_spouse & incapable & ~(has_employment | is_student)
        individually_eligible = has_employment | is_student | special_need
        # Fallback for non-derivable activities (E&T, job search,
        # DFS protective referrals, transitional work, homelessness, etc.)
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        # Both parents must need care (DSSM 11003.8).
        first, second = co_resident_parent_indices(person, year)
        counts = person("own_children_in_household", year)
        counted = reported(person, "own_children_in_household", year) & (counts > 0)
        parents = is_head_or_spouse
        if np.any(counted | (first >= 0) | (second >= 0) | relies_on_care):
            units = spm_unit.members_entity_id
            child = person("de_poc_eligible_child", period)
            outside = person("de_poc_is_outside_family", year)
            needs_care = person.spm_unit.any(relies_on_care)
            # Keep the generation inference for incomplete relationships
            # in working or studying families, including dependent teens.
            age = person("age", year)
            filer_age = person.tax_unit.max(where(is_head_or_spouse, age, 0))
            peer = (filer_age > 0) & (abs(age - filer_age) < PARENT_AGE_GAP) & ~outside
            open_slot = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            partial = child & open_slot
            # Check each resident independently, even if the other ID
            # names an absent parent or neither parent files the return.
            linked = np.zeros(person.count, dtype=bool)
            for parent in (first, second):
                local = child & (parent >= 0) & (units[parent] == units)
                required = ~open_slot | needs_care | peer[parent]
                linked[parent[local & required]] = True
            unlinked = (
                counted
                & (counts > linked_child_count(person, year))
                & person.spm_unit.any(partial)
            )
            # When the only minor is eligible, an unmatched count can
            # identify that child regardless of the two adults' ages.
            adult = person("is_adult", year)
            only_child = (person.household.sum(~adult) == 1) & person.spm_unit.any(
                partial & ~adult
            )
            inferred = unlinked & (peer | (adult & only_child & ~outside))
            # Do not grant a new award on incapacity alone if an idle
            # adult could fill an open slot and is not a known nonparent.
            unknown = needs_care & adult & ~outside & person.spm_unit.any(partial)
            parents = parents | linked | inferred | unknown
        n_parents = spm_unit.sum(parents)
        n_qualifying = spm_unit.sum(parents & individually_eligible)
        all_parents_qualify = n_qualifying >= n_parents
        return all_parents_qualify | fallback
