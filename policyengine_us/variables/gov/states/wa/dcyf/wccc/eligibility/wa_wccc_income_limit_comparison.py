from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_is_outside_family import (
    outside_family,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_smi_limit import (
    annual_smi_limit,
    decimal_values,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.income.wa_wccc_countable_income import (
    countable_sources,
)


def annual_cents(amount, per_year=1):
    # The lowest and highest yearly amounts, in whole cents, that a stored amount
    # can stand for. Core stores 32 bits. Up to $131,072 that is one amount. Above
    # it two neighboring cents can share one stored amount.
    half_step = np.spacing(np.abs(amount)).astype(np.float64) / 2
    amount = amount.astype(np.float64)
    nearest = np.round(amount * per_year * 100)
    lowest = np.ceil((amount - half_step) * per_year * 100)
    highest = np.floor((amount + half_step) * per_year * 100)
    return min_(lowest, nearest), max_(highest, nearest)


def annual_income_range(spm_unit, period, parameters):
    # Mirror wa_wccc_countable_income at each source's native frequency, in
    # dollars. Dividing annual wages first or adding in float32 can lose a cent.
    supplied = spm_unit.simulation._get_recorded_input_array
    monthly_income = supplied("wa_wccc_countable_income", period)
    if monthly_income is not None:
        income = decimal_values(monthly_income) * MONTHS_IN_YEAR
        return income, income
    person = spm_unit.members
    paid_low, paid_high = annual_cents(
        person("child_support_expense", period.this_year)
    )
    outside = outside_family(person, period) | person(
        "wa_wccc_custodian_not_counted", period
    )
    lowest = where(outside, 0, -paid_high)
    highest = where(outside, 0, -paid_low)
    for name, excluded in countable_sources(person, period, parameters, outside):
        monthly = person.entity.get_variable(name).definition_period == MONTH
        low, high = annual_cents(
            person(name, period if monthly else period.this_year),
            MONTHS_IN_YEAR if monthly else 1,
        )
        lowest = lowest + where(excluded, 0, low)
        highest = highest + where(excluded, 0, high)
    return spm_unit.sum(lowest) / 100, spm_unit.sum(highest) / 100


def annual_income(spm_unit, period, parameters):
    # The two ends differ only for an amount above $131,072. If a limit lies
    # between them, the stored amount can't show on which side it is, and the
    # stored monthly amounts decide. Equality passes there, except for a family
    # whose assets leave only the strict homeless route.
    lowest, highest = annual_income_range(spm_unit, period, parameters)
    stored_income = spm_unit("wa_wccc_countable_income", period)
    stored_limit = spm_unit("wa_wccc_smi_limit", period)
    fits = where(
        spm_unit("is_ccdf_asset_eligible", period.this_year),
        stored_income <= stored_limit,
        stored_income < stored_limit,
    )
    return where(fits, lowest, highest)


class wa_wccc_income_limit_comparison(Variable):
    value_type = int
    entity = SPMUnit
    label = "Washington WCCC income relative to the SMI limit"
    documentation = "Minus one below the limit, zero at equality, one above."
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0065",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0023",
    )

    def formula(spm_unit, period, parameters):
        monthly_limit = spm_unit.simulation._get_recorded_input_array(
            "wa_wccc_smi_limit", period
        )
        if monthly_limit is not None:
            limit = decimal_values(monthly_limit) * MONTHS_IN_YEAR
        else:
            rate = decimal_values(spm_unit("wa_wccc_smi_rate", period))
            limit = annual_smi_limit(spm_unit, period, parameters, rate)
        income = annual_income(spm_unit, period, parameters)
        # Ignore only binary64 arithmetic noise at equality.
        equal = np.isclose(income, limit, rtol=8 * np.finfo(np.float64).eps, atol=0)
        return where(equal, 0, np.sign(income - limit))
