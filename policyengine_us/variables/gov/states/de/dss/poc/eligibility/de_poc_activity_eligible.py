from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        individually_eligible = has_employment | is_student
        # Fallback for non-derivable activities (E&T, job search,
        # DFS protective referrals, transitional work, homelessness, etc.)
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        # Both parents must need care (DSSM 11003.8). A parent's special
        # need can qualify under 11003.8 E and 11003.7.8.
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        parents = is_head_or_spouse
        both_named = (first >= 0) & (second >= 0)
        if np.any(both_named):
            units = spm_unit.members_entity_id
            shared_child = (
                both_named
                & person("de_poc_eligible_child", period)
                & (units[first] == units)
                & (units[second] == units)
                & (is_head_or_spouse[first] | is_head_or_spouse[second])
            )
            rows = np.concatenate((first[shared_child], second[shared_child]))
            linked = np.bincount(rows, minlength=person.count) > 0
            parents = parents | (
                linked
                & person("is_tax_unit_dependent", year)
                & ~person("is_disabled", year)
                & ~person("is_incapable_of_self_care", year)
            )
        n_parents = spm_unit.sum(parents)
        n_qualifying = spm_unit.sum(parents & individually_eligible)
        all_parents_qualify = n_qualifying >= n_parents
        return all_parents_qualify | fallback
