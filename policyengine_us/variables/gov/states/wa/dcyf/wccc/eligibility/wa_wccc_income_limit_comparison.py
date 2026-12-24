from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def decimal_values(values):
    # Core stores dollars and rates as float32. Use their shortest round-trip
    # decimal representation before arithmetic (e.g. 0.65, not 0.649999976).
    # Unlike cent rounding, this preserves fractional monthly amounts.
    if values.dtype == np.float32:
        return values.astype(str).astype(np.float64)
    return values.astype(np.float64)


def annual_income(spm_unit, period, parameters):
    # Mirror wa_wccc_countable_income at each source's native frequency.
    # Dividing annual wages first or aggregating in float32 can lose a cent.
    sources = parameters(period).gov.states.wa.dcyf.wccc.sources
    person = spm_unit.members
    total = -decimal_values(person("child_support_expense", period.this_year))
    for name in sources:
        monthly = person.entity.get_variable(name).definition_period == MONTH
        amount = decimal_values(person(name, period if monthly else period.this_year))
        total += amount * MONTHS_IN_YEAR if monthly else amount
    return spm_unit.sum(total)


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
        supplied = spm_unit.simulation.input_variables
        if "wa_wccc_countable_income" in supplied:
            income = (
                decimal_values(spm_unit("wa_wccc_countable_income", period))
                * MONTHS_IN_YEAR
            )
        else:
            income = annual_income(spm_unit, period, parameters)
        if "wa_wccc_smi_limit" in supplied:
            limit = (
                decimal_values(spm_unit("wa_wccc_smi_limit", period)) * MONTHS_IN_YEAR
            )
        else:
            year = period.start.year - (period.start.month < 10)
            size = spm_unit("spm_unit_size", period.this_year)
            state = spm_unit.household("state_code_str", period.this_year)
            rate = decimal_values(spm_unit("wa_wccc_smi_rate", period))
            limit = smi(size, state, f"{year}-10-01", parameters) * rate
        # Ignore only binary64 arithmetic noise at equality.
        equal = np.isclose(income, limit, rtol=8 * np.finfo(np.float64).eps, atol=0)
        return where(equal, 0, np.sign(income - limit))
