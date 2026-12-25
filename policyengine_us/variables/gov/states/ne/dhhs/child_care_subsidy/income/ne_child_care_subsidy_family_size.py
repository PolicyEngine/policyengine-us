from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ne_child_care_subsidy_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy family size"
    documentation = (
        "The SPM unit represents one subsidy applicant family. If parent IDs "
        "identify one separate minor-parent family within that unit, its minor "
        "parents and their children set the size for the income and fee limits. "
        "Supply separate SPM units when applying for multiple subsidy families "
        "or when their relationships are unknown. Verified unborn children "
        "count only in the family of the person expecting them."
    )
    defined_for = StateCode.NE
    reference = (
        # PDF pages 10-11
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=10",
        "https://dhhs.ne.gov/Documents/Title-392-Complete.pdf#page=8",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        year = period.this_year
        born_members = spm_unit("spm_unit_size", year)
        if not p.count_unborn_children:
            return born_members

        person = spm_unit.members
        first, second = co_resident_parent_indices(person, year)
        unit = spm_unit.members_entity_id
        first_local = (first >= 0) & (unit[first] == unit)
        second_local = (second >= 0) & (unit[second] == unit)

        # A minor parent in a three-generation family lives with both their
        # own parent and their child. The links identify these relationships.
        minor_with_parent = (person("monthly_age", period) < p.adult_age) & (
            first_local | second_local
        )
        through_first = first_local & minor_with_parent[first]
        through_second = second_local & minor_with_parent[second]
        parent_rows = np.concatenate((first[through_first], second[through_second]))
        minor_parent = np.bincount(parent_rows, minlength=person.count) > 0
        minor_parents = spm_unit.sum(minor_parent)
        common_child = spm_unit.any(through_first & through_second)
        separate_family = (minor_parents == 1) | ((minor_parents == 2) & common_child)
        family_member = (
            ~spm_unit.project(separate_family)
            | minor_parent
            | through_first
            | through_second
        )

        unborn = max_(
            person("ne_child_care_subsidy_verified_unborn_children", period), 0
        )
        return (
            born_members
            - spm_unit.sum(~family_member)
            + spm_unit.sum(unborn * family_member)
        )
