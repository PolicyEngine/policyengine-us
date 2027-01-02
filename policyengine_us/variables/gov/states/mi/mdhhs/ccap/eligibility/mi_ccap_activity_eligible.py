from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility._need_reasons import (
    lacks_need_reason_by_child,
)


class mi_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan CDC based on need reasons"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=5"
    )

    def formula(spm_unit, period, parameters):
        # BEM 703 p.4-14: each parent/substitute-parent (P/SP) must have a
        # valid need reason; in a two-parent household both must. We model
        # employment/self-employment (hours worked), school and training
        # (full-time status or approved hours), and family preservation
        # (protective services). We use hours before labor supply responses to
        # avoid a circular dependency with the labor supply model.
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        hours_worked = person("weekly_hours_worked_before_lsr", period.this_year)
        is_employed = hours_worked > 0
        is_student = person("is_full_time_student", period.this_year)
        p = parameters(period).gov.states.mi.mdhhs.ccap
        if p.authorized_hours.school_hours_count:
            school_hours = person("mi_ccap_weekly_school_hours", period.this_year)
            is_student = is_student | (school_hours > 0)
        needs_protective_services = person(
            "receives_or_needs_protective_services", period.this_year
        )
        has_need_reason = is_employed | is_student | needs_protective_services
        # Every P/SP must individually have a need reason.
        lacks_need_reason = is_head_or_spouse & ~has_need_reason
        p = parameters(period).gov.states.mi.mdhhs.ccap
        if p.eligibility.need_reasons_by_child:
            lacks_need_reason = lacks_need_reason_by_child(
                spm_unit, period, is_head_or_spouse, has_need_reason
            )
        all_psp_have_need_reason = ~spm_unit.any(lacks_need_reason)
        # Fallback: the unit can also qualify via the federal CCDF activity-test
        # input, which covers approved BEM 703 need reasons we don't model
        # individually (job search, education/training, treatment, temporary
        # leave from work or school, etc.).
        meets_ccdf_activity_test = spm_unit(
            "meets_ccdf_activity_test", period.this_year
        )
        return all_psp_have_need_reason | meets_ccdf_activity_test
