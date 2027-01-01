from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    countable_income_cents,
    family_size,
    income_within_schedule,
    month_parts,
)


def within_own_size_limit(spm_unit, period, parameters):
    """Whether income is within the limit for the family's own size."""
    p = parameters(period).gov.states.vt.dcf.ccfap.income
    countable_income = spm_unit("vt_ccfap_countable_income", period)
    fpg = spm_unit("vt_ccfap_family_fpg", period)
    income_limit = fpg * p.fpl_limit
    # Until October 2021 the state's fee scale ended at a lower level. The
    # model has no other part of it.
    size = family_size(spm_unit, period, parameters)
    column = clip(size, p.schedule.min_size, p.schedule.max_size)
    fee_scale_limit = p.fee_scale_limit[column] * MONTHS_IN_YEAR * 100
    cents = countable_income_cents(spm_unit, period, parameters)
    return (countable_income <= income_limit) & (cents <= fee_scale_limit)


def within_a_schedule(spm_unit, period, parameters):
    """Whether income is within a schedule in effect in the month."""
    # A family that qualifies only from a new schedule's first day is eligible
    # in that month. vt_ccfap_child_payment pays nothing for the days before.
    eligible = False
    for day, _ in month_parts(period, parameters):
        eligible = eligible | income_within_schedule(spm_unit, period, parameters, day)
    return eligible


class vt_ccfap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Income eligible for Vermont CCFAP"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=9",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/ACT-76-FAQs.pdf#page=7",
        # Section (a)(2)
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        # Schedule effective March 22, 2026
        "https://dcf.vermont.gov/benefits/ccfap/income-guidelines",
        # Rates before and after July 2, 2023
        "https://legislature.vermont.gov/assets/Legislative-Reports/Act-76-CCFAP-Rates-Jan-2024.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        return within_own_size_limit(spm_unit, period, parameters)

    def formula_2022_08_01(spm_unit, period, parameters):
        # The first schedule took effect on July 31, 2022. Until July 2, 2023 the
        # state paid some programs less than the rates the model carries back (see
        # vt_ccfap_family_share). So the schedule rules families out here and
        # brings none in.
        own_size = within_own_size_limit(spm_unit, period, parameters)
        schedule = within_a_schedule(spm_unit, period, parameters)
        return own_size & schedule

    def formula_2023_07_01(spm_unit, period, parameters):
        return within_a_schedule(spm_unit, period, parameters)
