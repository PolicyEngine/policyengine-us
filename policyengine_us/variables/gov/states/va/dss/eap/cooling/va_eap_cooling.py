from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.cooling.va_eap_cooling_balance import (
    va_eap_cooling_bill,
)


class va_eap_cooling(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Virginia EAP cooling assistance electric bill payment"
    documentation = (
        "Manual J.6 caps the outstanding bill at the statewide maximum. The "
        "current maximum carries forward a reported 2025 figure. Annual electricity "
        "expense estimates the bill only if no balance is reported. Exact dates "
        "and first-come funding constraints are not modeled."
    )
    reference = (
        # PDF pages 123, 127-129
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=123",
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=12",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section63/",
    )
    defined_for = "va_eap_cooling_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.eap.cooling
        # Manual J.6: "The amount of assistance provided is the exact amount
        # of the bill not to exceed the appropriate maximum benefit."
        bill, _ = va_eap_cooling_bill(spm_unit, period)
        return min_(bill, p.electric_bill_maximum)
