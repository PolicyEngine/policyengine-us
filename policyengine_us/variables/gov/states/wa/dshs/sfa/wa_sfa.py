from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    get_wa_ssi_deduction_from_adults,
)
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_grant_helpers import (
    get_wa_countable_income,
    get_wa_issued_grant,
    get_wa_unrounded_grant,
)


def _countable_income(spm_unit, period, parameters):
    """Deduct the difference only once modeled standards start in 2015."""
    income = get_wa_countable_income(
        spm_unit,
        period,
        parameters,
        "wa_sfa_countable_income",
        "wa_sfa_student_earnings_exempt",
    )
    if period.start < instant("2015-01-01"):
        return max_(income, 0)
    earnings_exempt = spm_unit.members("wa_sfa_student_earnings_exempt", period)
    ssi_deduction = get_wa_ssi_deduction_from_adults(
        spm_unit, period, parameters, earnings_exempt, income
    )
    return max_(income - ssi_deduction, 0)


class wa_sfa(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington State Family Assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-412-0005",
    )
    defined_for = "wa_sfa_eligible"

    def formula(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_unrounded_grant(spm_unit, period, countable_income)

    def formula_1998_09_01(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_issued_grant(spm_unit, period, parameters, countable_income)
