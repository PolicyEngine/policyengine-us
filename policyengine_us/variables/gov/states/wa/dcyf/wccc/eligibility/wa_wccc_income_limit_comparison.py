from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_smi_limit import (
    annual_smi_limit,
    decimal_values,
)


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
        supplied = spm_unit.simulation._get_recorded_input_array
        monthly_income = supplied("wa_wccc_countable_income", period)
        monthly_limit = supplied("wa_wccc_smi_limit", period)
        if monthly_income is not None:
            income = decimal_values(monthly_income) * MONTHS_IN_YEAR
        else:
            income = annual_income(spm_unit, period, parameters)
        if monthly_limit is not None:
            limit = decimal_values(monthly_limit) * MONTHS_IN_YEAR
        else:
            limit = annual_smi_limit(spm_unit, period, parameters)
        # Ignore only binary64 arithmetic noise at equality.
        equal = np.isclose(income, limit, rtol=8 * np.finfo(np.float64).eps, atol=0)
        return where(equal, 0, np.sign(income - limit))
