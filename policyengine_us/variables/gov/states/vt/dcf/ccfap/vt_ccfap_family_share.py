from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    left_blank,
    month_average,
    month_parts,
    schedule_monthly_share,
)


def share_for_own_size(spm_unit, period, parameters):
    """The month's share, read with the guideline for the family's own size."""
    p = parameters(period).gov.states.vt.dcf.ccfap
    income = spm_unit("vt_ccfap_countable_income", period)
    fpg = spm_unit("vt_ccfap_family_fpg", period)
    fpl_ratio = where(fpg > 0, income / fpg, 0)

    exempt = spm_unit("vt_ccfap_categorically_exempt", period)

    weekly_share = p.family_share.scale.calc(fpl_ratio)
    monthly_share = weekly_share * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    return where(exempt, 0, monthly_share)


def scheduled_shares(spm_unit, period, parameters):
    """The month's share on the schedule in effect in each part of the month."""
    exempt = spm_unit("vt_ccfap_categorically_exempt", period)
    return [
        where(exempt, 0, schedule_monthly_share(spm_unit, period, parameters, day))
        for day, _ in month_parts(period, parameters)
    ]


def share_on_schedules(spm_unit, period, parameters):
    """The month's share on the schedules in effect, each counted by its days."""
    shares = scheduled_shares(spm_unit, period, parameters)
    return month_average(shares, period, parameters)


def calculated_share(spm_unit, period, parameters):
    """The month's share for a unit that enters none."""
    if period.start < (2022, 8, 1):
        return share_for_own_size(spm_unit, period, parameters)
    schedule = share_on_schedules(spm_unit, period, parameters)
    if period.start >= (2023, 7, 1):
        return schedule
    # The first schedule with weekly shares took effect on July 31, 2022.
    # Until July 2, 2023 the state paid less to a program with fewer than
    # five STARS. The model carries the five-STARS rates back and has no
    # input for the rating, so it reads the schedule only where the
    # schedule raises the share.
    return max_(share_for_own_size(spm_unit, period, parameters), schedule)


def shares_in_parts(spm_unit, period, parameters):
    """The month's share to take off the state's rates in each part of the month.

    A share that isn't the schedules' average counts on every day. The household can
    enter one, and before July 2023 the share for the family's own size can be higher.
    """
    month_share = spm_unit("vt_ccfap_family_share", period)
    blank = left_blank(spm_unit, "vt_ccfap_family_share", period)
    if blank.any():
        own_share = calculated_share(spm_unit, period, parameters)
        month_share = where(blank, own_share, month_share)
    if len(month_parts(period, parameters)) == 1:
        return [month_share]
    shares = scheduled_shares(spm_unit, period, parameters)
    scheduled = np.isclose(month_share, month_average(shares, period, parameters))
    return [where(scheduled, share, month_share) for share in shares]


class vt_ccfap_family_share(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP monthly family share (copayment)"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/Benefits/CCFAP-Income-Guidelines.pdf",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=17",
        # Section (a)(2)
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        # Schedule effective March 22, 2026
        "https://dcf.vermont.gov/benefits/ccfap/income-guidelines",
        # Rates before and after July 2, 2023
        "https://legislature.vermont.gov/assets/Legislative-Reports/Act-76-CCFAP-Rates-Jan-2024.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        return calculated_share(spm_unit, period, parameters)
