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
        "Enter an exception in each month it applies. A month without a "
        "reported reason uses ordinary leave, which requires separate monthly "
        "approval. That approval certifies prior participation and verified "
        "medical leave or job loss beyond the worker's control, without "
        "earnings. Report benefits only in months actually received if "
        "payments began during MA-EPD eligibility. A reason alone cannot "
        "establish approval."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057#stat.256B.057.9",
        "https://hcopub.dhs.state.mn.us/epm/2_3_5_1_3.htm",
    )

    def formula(person, period, parameters):
        # Benefits and disqualifying evidence apply only in the reported
        # month. A separate monthly approval is required even for ordinary leave.
        return person.filled_array(
            MinnesotaWorkerInterruption.APPROVED_LEAVE.index, dtype=np.int8
        )
