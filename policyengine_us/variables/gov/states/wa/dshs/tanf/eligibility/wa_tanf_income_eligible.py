from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


def _recover_monthly_f64(values):
    """Recover exact float64 monthly cents or annual-cent/12 shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    annual_prorated = np.round(raw_f64 * MONTHS_IN_YEAR, 2) / MONTHS_IN_YEAR
    is_annual_cent = annual_prorated.astype(np.float32) == values
    return where(
        is_monthly_cent,
        monthly_cents,
        where(is_annual_cent, annual_prorated, raw_f64),
    )


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = entity(variable_name, period.this_year).astype(np.float64)
        return np.round(annual, 2) / MONTHS_IN_YEAR
    return _recover_monthly_f64(entity(variable_name, period))


def _person_gross_earned_f64(person, period, parameters):
    # Read tanf_gross_earned_income unconditionally so Core records the
    # dependency for branch invalidation and honors reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    ) or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        return _recover_monthly_f64(monthly_gross)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total = total + _monthly_exact_f64(person, source, period)
    return total


def _wa_cash_income_eligible(spm_unit, period, parameters, student_earnings_exempt):
    person = spm_unit.members
    member_earnings = _person_gross_earned_f64(person, period, parameters)
    gross_earned = np.round(
        spm_unit.sum(where(student_earnings_exempt, 0.0, member_earnings)),
        9,
    )
    p = parameters(period).gov.states.wa.dshs.tanf
    size = spm_unit("spm_unit_size", period.this_year)
    size_capped = min_(size, p.maximum_family_size)
    gross_earned_eligible = gross_earned < p.income.limit[size_capped].astype(
        np.float64
    )

    countable_income = spm_unit("wa_tanf_countable_income", period)
    payment_standard = spm_unit("wa_tanf_payment_standard", period)
    countable_eligible = countable_income < payment_standard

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
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        student_earnings_exempt = person("wa_tanf_student_earnings_exempt", period)
        return _wa_cash_income_eligible(
            spm_unit, period, parameters, student_earnings_exempt
        )
