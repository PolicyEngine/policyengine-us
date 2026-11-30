from policyengine_us.model_api import *


class MedicaidAKPFDPaymentTiming(Enum):
    UNKNOWN = "Receipt month unknown"
    INCOME_MONTH = "Received in the Medicaid income month"
    OTHER_MONTH = "Received in another month"


class medicaid_ak_pfd_payment_timing(Variable):
    value_type = Enum
    possible_values = MedicaidAKPFDPaymentTiming
    default_value = MedicaidAKPFDPaymentTiming.UNKNOWN
    entity = Person
    label = "Timing of the Alaska dividend with energy relief for Medicaid"
    documentation = (
        "For a dividend paid with taxable Alaska energy relief, indicate "
        "whether the person received the combined payment in the month "
        "Medicaid assesses. The annual model assumes the energy relief "
        "arrived in another month when receipt timing is unknown, and "
        "keeps its annual estimate of the regular dividend."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)(1)",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-509-0375",
    )
