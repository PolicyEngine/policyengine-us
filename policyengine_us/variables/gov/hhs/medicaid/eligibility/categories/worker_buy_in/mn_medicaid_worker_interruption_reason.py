from policyengine_us.model_api import *


class MinnesotaWorkerInterruption(Enum):
    APPROVED_LEAVE = "Approved medical leave or involuntary job loss"
    UNEMPLOYMENT_INSURANCE = "Chapter 268 unemployment benefits begun while enrolled"
    PAID_LEAVE = "Chapter 268B family or medical leave benefits begun while enrolled"
    NONQUALIFYING = "Unverified medical condition or worker-attributable job loss"


class mn_medicaid_worker_interruption_reason(Variable):
    value_type = Enum
    possible_values = MinnesotaWorkerInterruption
    default_value = MinnesotaWorkerInterruption.APPROVED_LEAVE
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.MN
    label = "Minnesota MA-EPD reason for approved coverage without work"
    documentation = (
        "Report the reason with each approved work interruption month. "
        "The default approval certifies prior participation and verified "
        "medical leave or job loss beyond the worker's control, without "
        "earnings. Report benefits only in months actually received if "
        "payments began during MA-EPD eligibility. A reason alone cannot "
        "establish approval."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057#stat.256B.057.9",
        "https://hcopub.dhs.state.mn.us/epm/2_3_5_1_3.htm",
    )
