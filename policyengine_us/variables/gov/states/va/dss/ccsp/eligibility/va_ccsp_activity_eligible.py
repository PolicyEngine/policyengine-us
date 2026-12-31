from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility._va_ccsp_named_parents import (
    additional_activity_parents,
    named_parents,
)


class va_ccsp_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Activity-eligible for Virginia Child Care Subsidy Program"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section20/",
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section30/",
        # PDF pages 30, 52
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=30",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.ccsp.activity
        person = spm_unit.members
        member = person("va_ccsp_family_member", period.this_year)
        is_head_or_spouse = member & person(
            "is_tax_unit_head_or_spouse", period.this_year
        )
        adult = person("age", period.this_year) >= 18
        role = person("va_ccsp_family_role", period.this_year)
        roles = role.possible_values
        named, _ = named_parents(spm_unit, period, adult, role)
        entered = (role == roles.PARENT) | (role == roles.OTHER_CARETAKER)
        tested = is_head_or_spouse | (adult & entered) | named
        # When the tax head is outside the family, there may be no identified adult.
        tested = tested | (adult & member & ~person.spm_unit.any(tested))
        # Guidance Manual p. 52. Keep the adult fallback independent of
        # whether a minor or an additional parent can be identified.
        if (period.start.year, period.start.month) >= (2023, 5):
            tested = tested | additional_activity_parents(spm_unit, period, member)
        hours_worked = person("weekly_hours_worked", period.this_year)
        is_in_school = person("is_full_time_student", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        is_active = (hours_worked >= p.min_hours_per_week) | is_in_school
        meets_requirement = is_active | is_disabled
        has_active_parent = spm_unit.sum(tested & is_active) >= 1
        all_covered = spm_unit.sum(tested & ~meets_requirement) == 0
        modeled_eligible = has_active_parent & all_covered
        # meets_ccdf_activity_test covers activities not individually
        # modeled: job search, education/training, VIEW/SNAP E&T,
        # CPS referral, and temporary leave.
        ccdf_activity = spm_unit("meets_ccdf_activity_test", period.this_year)
        return modeled_eligible | ccdf_activity
