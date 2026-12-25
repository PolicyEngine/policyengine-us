from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_grant_helpers import (
    get_wa_countable_income,
    get_wa_issued_grant,
    get_wa_unrounded_grant,
)


def _countable_income(spm_unit, period, parameters):
    return get_wa_countable_income(
        spm_unit,
        period,
        parameters,
        "wa_tanf_countable_income",
        "wa_tanf_student_earnings_exempt",
    )


class wa_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-412-0005",
        "https://lawfilesext.leg.wa.gov/law/wsr/1998/18/98-16-044.htm",
    )
    defined_for = "wa_tanf_eligible"

    def formula(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_unrounded_grant(spm_unit, period, countable_income)

    def formula_1998_09_01(spm_unit, period, parameters):
        countable_income = _countable_income(spm_unit, period, parameters)
        return get_wa_issued_grant(spm_unit, period, parameters, countable_income)
