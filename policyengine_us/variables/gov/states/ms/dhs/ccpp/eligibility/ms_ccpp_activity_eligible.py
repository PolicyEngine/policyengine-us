from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_military_retirement_income import (
    current_roles,
    MSCCPPFamilyRole,
)


class ms_ccpp_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Mississippi CCPP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.mdhs.ms.gov/wp-content/uploads/2026/01/CCPP-Policy-Manual_Final_1142025.pdf#page=30"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.eligibility
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Use the pre-labor-supply-response hours to avoid a circular dependency
        # with the labor supply response cycle.
        hours_worked = person("weekly_hours_worked_before_lsr", period.this_year)
        meets_work_requirement = hours_worked >= p.activity_hours
        # Full-time school or approved training also satisfies the requirement.
        is_student = person("is_full_time_student", period.this_year)
        # The activity requirement is waived for an SSI-disabled parent.
        is_ssi_disabled = person("is_ssi_disabled", period.this_year)
        # Rule 5.1(3) also waives the requirement for a parent with a
        # life-threatening illness; we don't track that at the moment.
        individually_eligible = meets_work_requirement | is_student | is_ssi_disabled
        role = current_roles(person, period)
        # Keep the filing proxy for unresolved households and teen parents.
        responsible = (role == MSCCPPFamilyRole.RESPONSIBLE.index) & (
            person("is_adult", period.this_year) | is_head_or_spouse
        )
        tested = responsible | (
            (role == MSCCPPFamilyRole.NOT_STATED.index) & is_head_or_spouse
        )
        return spm_unit.any(tested) & ~spm_unit.any(tested & ~individually_eligible)
