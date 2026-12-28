from policyengine_us.model_api import *


class nc_scca_child_care_covered(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Child's care is covered under an NC SCCA need"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        eligible_child = person("nc_scca_child_eligible", period)
        child_need = person("nc_scca_child_need_eligible", period)
        caretaker_need = person("nc_scca_child_caretaker_need_eligible", period)
        spm_unit = person.spm_unit
        family_need = spm_unit("nc_scca_caretaker_need_eligible", period)
        other_need = spm_unit("meets_ccdf_activity_test", period.this_year)
        # Explicit unit-level need or entry inputs can authorize care when
        # the individual routes are unspecified.
        specified_route = family_need | spm_unit.any(child_need)
        caretaker_override = family_need & ~spm_unit.any(caretaker_need)
        return eligible_child & (
            child_need
            | (family_need & caretaker_need)
            | caretaker_override
            | other_need
            | ~specified_route
        )
