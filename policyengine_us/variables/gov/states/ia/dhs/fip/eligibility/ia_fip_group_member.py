from policyengine_us.model_api import *


class ia_fip_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Iowa FIP eligible group"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31"
    )

    def formula(person, period, parameters):
        role = person("ia_fip_caretaker_role", period)
        r = role.possible_values
        family_member = (
            person("ia_fip_child_has_caretaker", period)
            | (role == r.PARENT)
            | (role == r.INCLUDED_RELATIVE)
        )
        applicant = person("ia_fip_separate_applicant", period)
        # The only adults in a separate grant are the applying parents.
        family_member = where(
            person.spm_unit.any(applicant),
            applicant | person("ia_fip_child_has_caretaker", period),
            family_member,
        )
        return (
            family_member
            & person("ia_fip_immigration_status_eligible_person", period)
            & ~person("ia_fip_excluded_for_ssi", period)
        )
