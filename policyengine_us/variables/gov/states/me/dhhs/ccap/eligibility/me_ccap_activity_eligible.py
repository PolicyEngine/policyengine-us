from policyengine_us.model_api import *


class me_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Maine CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=12"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        hours_worked = person("weekly_hours_worked", period.this_year)
        is_employed = hours_worked > 0
        is_student = person("is_full_time_student", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        individually_eligible = is_employed | is_student | is_disabled
        family_adult = is_head_or_spouse & person("me_ccap_family_member", period)
        # For child-only families, check the child's tax-unit carers.
        # Separate filers in the SPM unit need not be caregivers.
        child = person("me_ccap_eligible_child", period)
        carer = is_head_or_spouse & person.tax_unit.any(child)
        return where(
            spm_unit.any(family_adult),
            ~spm_unit.any(family_adult & ~individually_eligible),
            # Preserve the existing benefit for a child alone in the unit.
            spm_unit.any(child) & ~spm_unit.any(carer & ~individually_eligible),
        )
