from policyengine_us.model_api import *


class NdTanfMarriageHistory(Enum):
    UNKNOWN = "Unknown"
    NEVER_MARRIED = "Never married"
    EVER_MARRIED = "Ever married"


class nd_tanf_marriage_history(Variable):
    value_type = Enum
    possible_values = NdTanfMarriageHistory
    default_value = NdTanfMarriageHistory.UNKNOWN
    entity = Person
    label = "Marriage history for North Dakota TANF"
    documentation = "Whether the person has ever married as of the benefit month."
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_15_30.htm"
    defined_for = StateCode.ND
