from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


october_2025_reimbursement = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates.in_ccdf_max_rate_per_child"
).october_2025_reimbursement


class in_ccdf(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF benefit amount"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible"
    reference = (
        # PDF pages 44-45.
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=14",
    )
    documentation = (
        "Child care expenses are reported for the SPM unit. The model pools "
        "expenses and reimbursement caps, then allocates capped expenses "
        "among eligible vouchers in proportion to their caps. The copay is "
        "applied youngest first. The minimum applies to active vouchers "
        "starting with the October 4, 2026 manual edition."
    )

    def formula(spm_unit, period):
        maximum_rate = add(spm_unit, period, ["in_ccdf_max_rate_per_child"])
        expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        copay = spm_unit("in_ccdf_copay", period)
        return max_(min_(expenses, maximum_rate) - copay, 0)

    def formula_2025_10_01(spm_unit, period, parameters):
        old_rate, new_rate, old_share = october_2025_unit_reimbursement(
            spm_unit, period, parameters
        )
        expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        copay = spm_unit("in_ccdf_copay", period)
        # Apply each schedule's cap for the days that schedule is in effect.
        old_capped = min_(expenses, old_rate)
        new_capped = min_(expenses, new_rate)
        capped_expenses = old_share * old_capped + (1 - old_share) * new_capped
        return max_(capped_expenses - copay, 0)

    formula_2025_11_01 = formula

    def formula_2026_10_01(spm_unit, period, parameters):
        voucher_rates = spm_unit.members("in_ccdf_max_rate_per_child", period)
        maximum_rate = spm_unit.sum(voucher_rates)
        expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        capped_expenses = min_(expenses, maximum_rate)
        monthly_copay = spm_unit("in_ccdf_copay", period)
        subsidy = max_(capped_expenses - monthly_copay, 0)

        # Use the minimum starting with the effective date of the cited manual.
        effective_date = date(2026, 10, 4)
        days_with_minimum = (period.stop.date - effective_date).days + 1
        month_share = np.clip(days_with_minimum, 0, period.days) / period.days
        rates = parameters(period.stop).gov.states["in"].fssa.ccdf.rates
        monthly_minimum = (
            rates.minimum_voucher_subsidy
            * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
            * month_share
        )
        enrolled = spm_unit("is_in_ccdf_enrolled", period)
        offset_vouchers = count_offset_vouchers(
            spm_unit,
            period,
            voucher_rates,
            maximum_rate,
            capped_expenses,
            monthly_copay,
        )
        return subsidy + enrolled * offset_vouchers * monthly_minimum


def october_2025_unit_reimbursement(spm_unit, period, parameters):
    # An explicit monthly ceiling applies under both schedules.
    if has_input_for_period(spm_unit.simulation, "in_ccdf_max_rate_per_child", period):
        maximum_rate = add(spm_unit, period, ["in_ccdf_max_rate_per_child"])
        return maximum_rate, maximum_rate, 1

    old_rate, new_rate, old_share = october_2025_reimbursement(
        spm_unit.members, period, parameters
    )
    eligible = spm_unit.members("in_ccdf_eligible_child", period)
    return (
        spm_unit.sum(old_rate * eligible),
        spm_unit.sum(new_rate * eligible),
        old_share,
    )


def count_offset_vouchers(
    spm_unit, period, voucher_rates, maximum_rate, capped_expenses, monthly_copay
):
    unit_ids = spm_unit.members_entity_id
    ages = spm_unit.members("age", period.this_year)
    order = np.lexsort((ages, unit_ids))
    units = unit_ids[order]
    rates = voucher_rates[order]

    # Accumulate the youngest vouchers' caps, resetting the sum for each unit.
    cumulative_rates = np.cumsum(rates, dtype=np.float64)
    starts = np.flatnonzero(np.diff(units, prepend=-1))
    offsets = np.r_[0, cumulative_rates][starts]
    cumulative_rates -= np.repeat(offsets, np.diff(starts, append=len(units)))
    unit_rates = maximum_rate[units]
    cumulative_share = np.divide(
        cumulative_rates,
        unit_rates,
        out=np.zeros_like(cumulative_rates),
        where=unit_rates > 0,
    )
    unit_expenses = capped_expenses[units]
    offset = (
        (rates > 0)
        & (unit_expenses > 0)
        & (monthly_copay[units] > cumulative_share * unit_expenses)
    )
    return np.bincount(units, weights=offset, minlength=spm_unit.count)
