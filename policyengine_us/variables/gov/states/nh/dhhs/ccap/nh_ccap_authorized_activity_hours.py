from policyengine_us.model_api import *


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
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        hours = person("weekly_hours_worked", period.this_year)
        # He-C 6910.07(q): for two-parent households, use the lowest hours
        head_spouse_hours = where(is_head_or_spouse, hours, np.inf)
        lowest_hours = spm_unit.min(head_spouse_hours)
        # He-C 6910.07(n): round hours up to the next whole number, so that
        # anything above 30 hours is full-time.
        return where(
            spm_unit("nh_ccap_reported_hours_apply", period),
            np.ceil(lowest_hours),
            lowest_hours,
        )
