from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = entity(variable_name, period.this_year).astype(np.float64)
        return np.round(annual, 2) / MONTHS_IN_YEAR
    monthly = entity(variable_name, period).astype(np.float64)
    return np.round(monthly, 2)


def _person_gross_earned_f64(person, period, parameters):
    # Read tanf_gross_earned_income unconditionally so Core records the
    # dependency for branch invalidation and honors reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
        return np.round(monthly_gross.astype(np.float64), 2)
    if reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        return monthly_gross.astype(np.float64)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total = total + _monthly_exact_f64(person, source, period)
    return total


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
        member_earnings = _person_gross_earned_f64(person, period, parameters)
        student_earnings_exempt = person("wa_tanf_student_earnings_exempt", period)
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
