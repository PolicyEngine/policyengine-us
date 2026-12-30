from policyengine_us.model_api import *


class mi_ccap_authorized_hours(Variable):
    value_type = float
    entity = SPMUnit
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.MI
    label = "Michigan CDC authorized hours per two-week pay period"
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EXF/BP/Public/BEM/710.pdf#page=1"
    )

    def formula(spm_unit, period, parameters):
        # BEM 710 p.1: biweekly need hours = activity hours over the two-week
        # pay period, plus 10 hours of travel time per pay period for each
        # need reason, rounded up to the next whole hour. We read work hours
        # before labor supply responses to avoid a circular dependency with
        # the labor supply model. We don't track meal periods.
        p = parameters(period).gov.states.mi.mdhhs.ccap
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
        biweekly_hours = weekly_hours * 2
        travel = where(
            biweekly_hours > 0, p.authorized_hours.travel_hours_per_pay_period, 0
        )
        # BEM 703 p.9-12 and 710 p.1: class, lab and study hours count too, and each
        # need reason adds its own travel time.
        if p.authorized_hours.school_hours_count:
            school_hours = 2 * max_(
                person("mi_ccap_weekly_school_hours", period.this_year), 0
            )
            travel = travel + where(
                school_hours > 0, p.authorized_hours.travel_hours_per_pay_period, 0
            )
            biweekly_hours = biweekly_hours + school_hours
        need_per_parent = np.ceil(biweekly_hours + travel)
        # BEM 710 p.2: for two-parent households, authorize on the parent with
        # the highest need hours (effective 2024-11-03). Non-P/SP members get
        # zero so they never raise the authorized hours.
        head_spouse_need = where(is_head_or_spouse, need_per_parent, 0)
        if p.two_parent_uses_highest_hours:
            need_hours = spm_unit.max(head_spouse_need)
        else:  # noqa
            # Prior rule (before 2024-11-03): authorize on the fewest hours.
            need_hours = spm_unit.min(where(is_head_or_spouse, need_per_parent, np.inf))
        return p.authorized_hours.tiers.calc(need_hours)
