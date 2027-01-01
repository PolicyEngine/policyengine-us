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
        special_need = person("is_disabled", year) | person(
            "is_incapable_of_self_care", year
        )
        individually_eligible = has_employment | is_student | special_need
        # Fallback for non-derivable activities (E&T, job search,
        # DFS protective referrals, transitional work, homelessness, etc.)
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        # Both parents must need care (DSSM 11003.8).
        first, second = co_resident_parent_indices(person, year)
        counts = person("own_children_in_household", year)
        counted = reported(person, "own_children_in_household", year) & (counts > 0)
        parents = is_head_or_spouse
        if np.any(counted | (first >= 0) | (second >= 0)):
            units = spm_unit.members_entity_id
            child = person("de_poc_eligible_child", period)
            shared = (
                child
                & (first >= 0)
                & (second >= 0)
                & (units[first] == units)
                & (units[second] == units)
                & (is_head_or_spouse[first] | is_head_or_spouse[second])
            )
            # With one parent known, the filer could be a grandparent.
            # Use the shared generation-gap assumption only for incomplete links.
            age = person("age", year)
            filer_age = person.tax_unit.max(where(is_head_or_spouse, age, 0))
            peer = (
                (filer_age > 0)
                & (abs(age - filer_age) < PARENT_AGE_GAP)
                & ~person("de_poc_is_outside_family", year)
            )
            open_slot = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            partial = child & open_slot
            named = where(first >= 0, first, second)
            local = partial & (named >= 0) & (units[named] == units)
            linked = linked_child_count(person, year, shared) > 0
            single = linked_child_count(person, year, local) > 0
            unlinked = (
                counted
                & (counts > linked_child_count(person, year))
                & person.spm_unit.any(partial)
            )
            parents = parents | (
                person("is_tax_unit_dependent", year)
                & (linked | (peer & (single | unlinked)))
            )
        n_parents = spm_unit.sum(parents)
        n_qualifying = spm_unit.sum(parents & individually_eligible)
        all_parents_qualify = n_qualifying >= n_parents
        return all_parents_qualify | fallback
