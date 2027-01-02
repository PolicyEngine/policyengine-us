from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility._va_ccsp_named_parents import (
    additional_activity_parents,
    children_in_care,
    named_parents,
    parent_activity,
    uncovered_children,
)


class va_ccsp_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Activity-eligible for Virginia Child Care Subsidy Program"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Parents under 18 are assumed to attend school unless their own "
        "is_full_time_student says otherwise. If that entry is missing, "
        "is_in_k12_school: false means the parent left school unless "
        "is_full_time_college_student is true. "
        "Enter is_full_time_student: false for a teenager who left school. "
        "Use parent IDs to identify their children. A child count alone "
        "leaves the parent in the whole family's activity test. "
        "is_in_secondary_school counts like college."
    )
    reference = (
        # 8VAC20-790-20(A)(9), need for care.
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section20/",
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section30/",
        # PDF pages 48 (3.3 A, need for care) and 52 (3.3 H, minor parents).
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=48",
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=52",
    )

    def formula(spm_unit, period, parameters):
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
        is_active, meets_requirement = parent_activity(person, period, parameters)
        has_coverage = True
        required = tested
        if (period.start.year, period.start.month) >= (2023, 5):
            additional, linked_minor = additional_activity_parents(
                spm_unit, period, member
            )
            tested = tested | additional
            adult_tested = person.spm_unit.any(tested & adult)
            child_specific = linked_minor & ~is_head_or_spouse & adult_tested
            required = tested & ~child_specific
            uncovered = uncovered_children(
                spm_unit, period, parameters, meets_requirement
            )
            has_coverage = ~spm_unit.any(uncovered) | spm_unit.any(
                children_in_care(spm_unit, period) & ~uncovered
            )
        # An active minor still supplies the activity when the adult is disabled.
        has_active_parent = spm_unit.sum(tested & is_active) >= 1
        all_covered = spm_unit.sum(required & ~meets_requirement) == 0
        modeled_eligible = has_active_parent & all_covered & has_coverage
        # meets_ccdf_activity_test covers activities not individually
        # modeled: job search, education/training, VIEW/SNAP E&T,
        # CPS referral, and temporary leave.
        ccdf_activity = spm_unit("meets_ccdf_activity_test", period.this_year)
        return modeled_eligible | ccdf_activity
