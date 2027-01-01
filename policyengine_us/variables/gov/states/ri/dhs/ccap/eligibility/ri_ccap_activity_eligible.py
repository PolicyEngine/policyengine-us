from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.ccap.ri_ccap_countable_income import (
    entered,
    family_roles,
)


class ri_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Rhode Island CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = (
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.2",
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.ccap
        person = spm_unit.members
        parent, _, _, unknown = family_roles(spm_unit, period.this_year, p)
        hours_worked = person("weekly_hours_worked", period.this_year)
        meets_work_requirement = hours_worked >= p.activity_requirements.weekly_hours
        is_student = person("is_full_time_student", period.this_year)
        base_eligible = (
            spm_unit.sum(parent & ~(meets_work_requirement | is_student)) == 0
        )
        reported = spm_unit("meets_ccdf_activity_test", period.this_year)
        reported_entered = entered(
            spm_unit, "meets_ccdf_activity_test", period.this_year
        )
        reported_denied = reported_entered & ~reported
        # A previous month's training can carry forward in the input series.
        in_training = entered(person, "is_in_work_program", period) & person(
            "is_in_work_program", period
        )
        annual_training = entered(
            person, "is_in_work_program", period, annual_only=True
        )
        in_training = in_training & ~(
            spm_unit.project(reported_denied) & annual_training
        )
        inactive = parent & ~(meets_work_requirement | is_student | in_training)
        inactive_count = spm_unit.sum(inactive)
        # An adult dependent with incomplete parent links could be a co-parent.
        unknown_idle = unknown & ~(meets_work_requirement | is_student | in_training)
        has_unknown_idle = spm_unit.any(unknown_idle)
        eligible = (
            reported | base_eligible | (~has_unknown_idle & (inactive_count == 0))
        )
        if period.start < (2024, 8, 1):
            return eligible
        # Section 4.6.4(A)(1)(a) excuses one parent unable to provide
        # routine care. Disability alone does not establish that inability.
        unable = person("is_incapable_of_self_care", period.this_year)
        exception = (
            ~has_unknown_idle
            & (spm_unit.sum(parent | unknown) <= 2)
            & (inactive_count == 1)
            & spm_unit.any(inactive & unable)
        )
        return eligible | exception
