from policyengine_us.model_api import *


class ri_medicaid_ltss_private_pay_rate(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island projected monthly private-pay LTSS rate ceiling"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Projected monthly private-pay rate for the applicant's institutional "
        "level of care in Rhode Island under 210-RICR-50-00-2 §§ 2.5(A), "
        "2.6, and 2.7(A) (e.g., $10,190/month nursing facility, $22,350/month "
        "ICF/I-DD, $55,500/month long-term hospital). Under § 2.5(A), total "
        "SSI-methodology countable income must be at or below this projected "
        "private-pay rate to qualify via the medically needy pathway. When "
        "explicitly supplied (>= 0), this rate is used for both the § 2.5(A) "
        "private-pay income ceiling and the § 2.5(B)(2)(a) excess-income "
        "absorption test separately from any Medicaid reimbursement rate "
        "entered on medicaid_ltss_cost_of_care. When omitted (-1), Rhode "
        "Island treats medicaid_ltss_cost_of_care as the projected private-pay "
        "rate. A monthly formula resets this input to -1 in unspecified months."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-2"

    def formula(person, period, parameters):
        return -1
