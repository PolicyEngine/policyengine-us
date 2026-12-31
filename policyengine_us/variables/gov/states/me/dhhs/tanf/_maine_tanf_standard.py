from policyengine_us.model_api import max_, min_, where


def maine_tanf_standard(spm_unit, period, parameters, schedule_name):
    tanf = parameters(period).gov.states.me.dhhs.tanf
    schedule = tanf[schedule_name]
    size = spm_unit("me_tanf_assistance_unit_size", period)
    pregnancy_only = spm_unit("me_tanf_pregnancy_only", period)
    child_only = spm_unit("me_tanf_child_only", period)
    # Pregnancy alone uses row one of the adult chart, but cannot restore
    # a grant when every person has been excluded.
    return chart_amount(
        tanf,
        schedule,
        where(pregnancy_only, min_(size, 1), size),
        child_only & ~pregnancy_only,
    )


def chart_amount(tanf, schedule, unit_size, child_only):
    row = min_(max_(unit_size, 1), tanf.max_unit_size)
    additional_members = max_(unit_size - tanf.max_unit_size, 0)
    amount = schedule.amount[row] + additional_members * schedule.additional_person

    if tanf.child_only_chart_available:
        child_only_amount = (
            schedule.child_only_amount[row]
            + additional_members * schedule.child_only_additional_person
        )
        amount = where(child_only, child_only_amount, amount)

    return where(unit_size > 0, amount, 0)
