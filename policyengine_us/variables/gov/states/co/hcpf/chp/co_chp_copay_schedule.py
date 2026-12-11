from policyengine_us.model_api import *


class COCHPCopaySchedule(Enum):
    UNKNOWN = "Unknown (state schedule)"
    COLORADO_ACCESS = "Colorado Access"
    DENVER_HEALTH = "Denver Health"
    KAISER_PERMANENTE = "Kaiser Permanente"
    ROCKY_MOUNTAIN_NO_COPAY = "Rocky Mountain Health Plans (no copay)"
    ROCKY_MOUNTAIN_LOW_COPAY = "Rocky Mountain Health Plans (low copay)"
    ROCKY_MOUNTAIN_HIGH_COPAY = "Rocky Mountain Health Plans (high copay)"


class co_chp_copay_schedule(Variable):
    value_type = Enum
    entity = Person
    possible_values = COCHPCopaySchedule
    default_value = COCHPCopaySchedule.UNKNOWN
    definition_period = YEAR
    label = "Colorado CHP+ medical plan copay schedule"
    defined_for = StateCode.CO
    documentation = (
        "Report the member's medical plan and, for Rocky Mountain Health "
        "Plans, the copay level printed on the member ID card. If unknown, "
        "the statewide schedule is used. Plan-specific amounts are "
        "available from 2025 where documented."
    )
    reference = (
        "https://hcpf.colorado.gov/sites/hcpf/files/FY26_27%20HCPF%20JBC%20Hearing%20Question%20Responses.pdf#page=109",
        # PDF pages 20-22
        "https://www.uhc.com/communityplan/assets/plandocuments/handbook/en/CO-RMHP-CHP%2B-Handbook-EN.pdf#page=20",
    )
