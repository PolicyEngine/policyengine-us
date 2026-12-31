from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_member import (
    ccs_head_or_spouse,
    ccs_teen_family_parents,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_school_attendance import (
    TXCCSSchoolAttendance,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_teen_parent_applicant import (
    ccs_parent_indices,
)


class tx_ccs_work_requirement_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS work requirement eligible"
    definition_period = MONTH
    # 40 TAC §809.50(a)–(c), PDF pages 32–33
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=32"
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.work_requirements

        person = spm_unit.members
        year = period.this_year
        is_exempt = person("tx_ccs_work_exempt", year)
        teen_applicant = person("tx_ccs_teen_parent_applicant", period)
        teen_family = person.spm_unit.any(teen_applicant)
        teen_family_parent = ccs_teen_family_parents(person, period)
        first, second = ccs_parent_indices(person, year)
        child = person("tx_ccs_eligible_child", period)
        parents = np.concatenate((first[child], second[child]))
        # Siblings can name the same parent. Count their hours only once.
        linked = np.bincount(parents[parents >= 0], minlength=person.count) > 0
        is_parent = where(
            teen_family, teen_family_parent, ccs_head_or_spouse(person, year) | linked
        )
        school = person("tx_ccs_school_attendance", period)
        # Monthly attendance overrides the annual student flag for a teen
        # applicant when tx_ccs_work_exempt was not explicitly supplied.
        if not has_input_for_period(person.simulation, "tx_ccs_work_exempt", year):
            is_exempt = where(
                teen_applicant
                & (school == TXCCSSchoolAttendance.NONE)
                & person("is_full_time_student", year),
                person("is_disabled", year),
                is_exempt,
            )
        is_exempt = is_exempt | (
            teen_applicant & (school == TXCCSSchoolAttendance.SECONDARY)
        )
        work_hours = person("weekly_hours_worked", year)

        # Count non-exempt parents and calculate their total work hours
        is_non_exempt_parent = is_parent & ~is_exempt
        num_non_exempt_parents = spm_unit.sum(is_non_exempt_parent)
        total_work_hours = spm_unit.sum(where(is_non_exempt_parent, work_hours, 0))

        # Determine work hours requirement based on non-exempt parents
        # If 0-1 non-exempt parents: 25 hours
        # If 2+ non-exempt parents: 50 hours
        requirement = where(num_non_exempt_parents > 1, p.two_parent, p.single_parent)

        # The SPM unit is eligible if the non-exempt parents' combined work
        # hours meet the requirement, or if every parent is exempt.
        household_meets_work_requirement = total_work_hours >= requirement
        all_parents_exempt = num_non_exempt_parents == 0
        return household_meets_work_requirement | all_parents_exempt
