from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_parameter_instant import (
    co_ccap_parameter_instant,
)
from policyengine_us.variables.gov.states.co.ccap.co_ccap_smi import (
    co_ccap_smi_limit,
)


class co_ccap_re_determination_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the re-determination of Colorado Child Care Assistance Program through income"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=10425&fileName=8%20CCR%201403-1#page=19",
        # PDF pages 41-42
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=41",
    )
    definition_period = MONTH
    # defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        monthly_gross_income = np.round(
            spm_unit("co_ccap_countable_income", period),
            2,
        )
        instant_str = co_ccap_parameter_instant(period)
        p = parameters(instant_str).gov.states.co.ccap
        income_limit = co_ccap_smi_limit(
            spm_unit, period, parameters, p.re_determination.smi_rate
        )
        return where(
            p.smi_limit_inclusive,
            monthly_gross_income <= income_limit,
            monthly_gross_income < income_limit,
        )
