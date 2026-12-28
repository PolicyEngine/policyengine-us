from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.income.ne_child_care_subsidy_family_member import (
    minor_parent_family,
)


class ne_child_care_subsidy_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy family size"
    documentation = (
        "The SPM unit represents one subsidy applicant family. If parent IDs "
        "identify one separate minor-parent family within that unit, its "
        "members include the minor parent's spouse and the other children "
        "under 19 of the parents or spouse. "
        "A covered bill outside that family keeps the whole unit together. "
        "Supply separate SPM units for multiple subsidy families "
        "or when their relationships are unknown. Verified unborn children "
        "of the minor parent's family are excluded when only people outside "
        "that family have a covered bill."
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
        family_member = person("ne_child_care_subsidy_family_member", period)
        unborn = max_(
            person("ne_child_care_subsidy_verified_unborn_children", period), 0
        )
        details = minor_parent_family(person, period, p)
        if details is not None:
            family, separate, inside_bill, outside_bill = details
            only_outside = separate & outside_bill & ~inside_bill
            unborn = where(family & spm_unit.project(only_outside), 0, unborn)
        return (
            born_members
            - spm_unit.sum(~family_member)
            + spm_unit.sum(unborn * family_member)
        )
