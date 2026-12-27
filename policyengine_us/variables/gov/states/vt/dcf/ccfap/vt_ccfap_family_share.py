from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    eligibility_entered,
    income_within_schedule,
    month_parts,
    schedule_monthly_share,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_state_rate import (
    weekly_state_rate,
)


def monthly_rates_on(spm_unit, period, parameters, day):
    """The month's rates for the unit's children in care, at that day's rates."""
    person = spm_unit.members
    month_rate = 0
    for start, weight in month_parts(period, parameters):
        month_rate = month_rate + weight * weekly_state_rate(
            person, period, parameters, start
        )
    day_rate = weekly_state_rate(person, period, parameters, day)
    child_rate = person("vt_ccfap_child_rate", period)
    return spm_unit.sum(child_rate * day_rate / month_rate)


def share_for_own_size(spm_unit, period, parameters):
    """The month's share, read with the guideline for the family's own size."""
    p = parameters(period).gov.states.vt.dcf.ccfap
    income = spm_unit("vt_ccfap_countable_income", period)
    fpg = spm_unit("spm_unit_fpg", period)
    fpl_ratio = where(fpg > 0, income / fpg, 0)

    exempt = spm_unit("vt_ccfap_categorically_exempt", period)

    weekly_share = p.family_share.scale.calc(fpl_ratio)
    monthly_share = weekly_share * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    return where(exempt, 0, monthly_share)


def share_on_schedules(spm_unit, period, parameters):
    """The month's share on the schedules in effect, each counted by its days."""
    parts = month_parts(period, parameters)
    if len(parts) > 1:
        within = {
            day: income_within_schedule(spm_unit, period, parameters, day)
            for day, _ in parts
        }
        entered = eligibility_entered(spm_unit, period, sum(within.values()) > 0)
    monthly_share = 0
    for day, weight in parts:
        share = schedule_monthly_share(spm_unit, period, parameters, day)
        if len(parts) > 1:
            # Each day the state pays the rates less the share. That is nothing
            # once the share covers the rates, and nothing before the family
            # qualifies, so the family then bears the rates. A family whose
            # eligibility the household enters qualifies on every day.
            rates = monthly_rates_on(spm_unit, period, parameters, day)
            qualifies = within[day] | entered
            borne = where(qualifies, min_(share, rates), rates)
            share = where(rates > 0, borne, share)
        monthly_share = monthly_share + weight * share
    exempt = spm_unit("vt_ccfap_categorically_exempt", period)
    return where(exempt, 0, monthly_share)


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
        return share_for_own_size(spm_unit, period, parameters)

    def formula_2022_08_01(spm_unit, period, parameters):
        # The first schedule with weekly shares took effect on July 31, 2022.
        # Until July 2, 2023 the state paid less to a program with fewer than
        # five STARS. The model carries the five-STARS rates back and has no
        # input for the rating, so it reads the schedule only where the
        # schedule raises the share.
        own_size = share_for_own_size(spm_unit, period, parameters)
        schedule = share_on_schedules(spm_unit, period, parameters)
        return max_(own_size, schedule)

    def formula_2023_07_01(spm_unit, period, parameters):
        return share_on_schedules(spm_unit, period, parameters)
