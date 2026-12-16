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
        child = person("ia_fip_is_child", period)
        # Keep one-person schedules available for standalone income tests.
        standalone_adult = (person.spm_unit.nb_persons() == 1) & ~child
        family_member = (
            child
            | (role == role.possible_values.PARENT)
            | (role == role.possible_values.INCLUDED_RELATIVE)
            | standalone_adult
        )
        return (
            family_member
            & person("ia_fip_immigration_status_eligible_person", period)
            & ~person("ia_fip_excluded_for_ssi", period)
        )
