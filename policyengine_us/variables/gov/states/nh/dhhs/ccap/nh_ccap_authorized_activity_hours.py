from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_activity_eligible import (
    activity_parents,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_student_earnings_unsettled import (
    full_time_student,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_reported_hours_apply import (
    reported_hours_apply,
)


class nh_ccap_authorized_activity_hours(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire CCAP authorized activity hours per week"
    reference = (
        "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-C-6910.07",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        parents = activity_parents(spm_unit, period)
        hours = person("weekly_hours_worked", year)
        # He-C 6910.16(a)(4) and 6910.07(i)(2): study and a disability qualify
        # too, but their hours can't be entered. Count such a parent as
        # full-time, except on their own or a joint return as before.
        added = parents & ~person("is_tax_unit_head_or_spouse", year)
        no_hours = added & (
            full_time_student(person, year) | person("is_disabled", year)
        )
        if no_hours.any():
            p = parameters(period).gov.states.nh.dhhs.ccap.service_level
            hours = where(
                no_hours, max_(hours, p.authorized_hours.thresholds[-1]), hours
            )
        # He-C 6910.07(q), (n): use the lower hours and round up.
        lowest_hours = spm_unit.min(where(parents, hours, np.inf))
        return where(
            reported_hours_apply(spm_unit, period, parameters),
            np.ceil(lowest_hours),
            lowest_hours,
        )
