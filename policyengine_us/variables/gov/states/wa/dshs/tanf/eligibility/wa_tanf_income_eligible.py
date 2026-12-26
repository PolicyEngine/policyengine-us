from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_income_deduction,
    get_wa_ssi_income_left_out,
)


def _input_month_match_counts(simulation, variable, period, values):
    """Count months in period.this_year whose stored input equals values."""
    holder = simulation.get_holder(variable)
    counts = np.zeros(len(values), dtype=np.int32)
    year_start = period.this_year.start
    for month_offset in range(MONTHS_IN_YEAR):
        month_period = year_start.offset(month_offset, MONTH).period(MONTH)
        if has_input_for_period(simulation, variable, month_period):
            month_array = holder.get_array(month_period)
            if month_array is not None:
                counts += month_array == values
    return counts


def _recover_monthly_f64(values, input_month_counts=None):
    """Recover exact float64 monthly cents or k-month prorated shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    if input_month_counts is not None:
        result = where(is_monthly_cent, monthly_cents, raw_f64)
        for k in range(2, MONTHS_IN_YEAR + 1):
            mask_k = input_month_counts == k
            if not np.any(mask_k):
                continue
            ak = np.round(raw_f64 * k, 2)
            prorated = ak / k
            is_k = (prorated.astype(np.float32) == values) | (
                (ak.astype(np.float32) / np.float32(k)) == values
            )
            result = where(mask_k & is_k, prorated, result)
        return result
    matched = is_monthly_cent
    result = where(matched, monthly_cents, raw_f64)
    for k in (12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2):
        ak = np.round(raw_f64 * k, 2)
        prorated = ak / k
        is_k = (prorated.astype(np.float32) == values) | (
            (ak.astype(np.float32) / np.float32(k)) == values
        )
        take = ~matched & is_k
        result = where(take, prorated, result)
        matched = matched | take
    return result


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = entity(variable_name, period.this_year).astype(np.float64)
        return np.round(annual, 2) / MONTHS_IN_YEAR
    values = entity(variable_name, period)
    counts = (
        _input_month_match_counts(entity.simulation, variable_name, period, values)
        if has_input_for_period(entity.simulation, variable_name, period)
        else None
    )
    return _recover_monthly_f64(values, counts)


def _person_gross_earned_f64(person, period, parameters):
    # Read tanf_gross_earned_income unconditionally so Core records the
    # dependency for branch invalidation and honors reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    has_input = has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    )
    if has_input or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        counts = (
            _input_month_match_counts(
                person.simulation, "tanf_gross_earned_income", period, monthly_gross
            )
            if has_input
            else None
        )
        return _recover_monthly_f64(monthly_gross, counts)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        # A business loss reduces neither the person's wages nor the income
        # from another business (WAC 388-450-0085(4)).
        total = total + max_(_monthly_exact_f64(person, source, period), 0)
    return total


def _wa_cash_income_eligible(
    spm_unit, period, parameters, student_earnings_exempt, countable_income
):
    person = spm_unit.members
    # An entered total can be a loss, which doesn't offset another person's
    # earnings (WAC 388-450-0085(4)).
    member_earnings = max_(_person_gross_earned_f64(person, period, parameters), 0)
    earnings_exempt = student_earnings_exempt | get_wa_ssi_income_left_out(
        person, period, parameters
    )
    gross_earned = np.round(
        spm_unit.sum(where(earnings_exempt, 0.0, member_earnings)),
        9,
    )
    p = parameters(period).gov.states.wa.dshs.tanf
    # The family for this limit includes people who would be in the unit but
    # can't get TANF, like a parent on SSI (WAC 388-450-0165(1)(a)).
    size = spm_unit("spm_unit_size", period.this_year)
    size_capped = min_(size, p.maximum_family_size)
    gross_earned_eligible = gross_earned < p.income.limit[size_capped].astype(
        np.float64
    )

    payment_standard = spm_unit("wa_tanf_payment_standard", period)
    ssi_deduction = get_wa_ssi_income_deduction(spm_unit, period, parameters)
    countable_eligible = countable_income < payment_standard + ssi_deduction

    return gross_earned_eligible & countable_eligible


class wa_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington TANF income eligible"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0035",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0162",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0085",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        student_earnings_exempt = person("wa_tanf_student_earnings_exempt", period)
        return _wa_cash_income_eligible(
            spm_unit,
            period,
            parameters,
            student_earnings_exempt,
            spm_unit("wa_tanf_countable_income", period),
        )
