from policyengine_us.model_api import *


class tx_ottanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas One-Time TANF grant available in an eligible month"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2410-general-policy#A2411",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf#C112",
    )
    defined_for = "tx_ottanf_eligible"

    def formula(spm_unit, period, parameters):
        return parameters(period).gov.states.tx.tanf.ottanf.payment_amount
