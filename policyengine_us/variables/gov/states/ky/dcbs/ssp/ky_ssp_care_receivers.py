from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class KYSSPCareReceivers(Enum):
    ONE = "One spouse receives care"
    BOTH = "Both spouses receive care"


class ky_ssp_care_receivers(Variable):
    value_type = Enum
    entity = Person
    label = "Kentucky SSP caretaker couple care receivers"
    documentation = (
        "Both spouses receive care when each has the caretaker category. For a "
        "couple in which one spouse receives care, enter that category for "
        "that spouse only."
    )
    definition_period = MONTH
    defined_for = StateCode.KY
    possible_values = KYSSPCareReceivers
    default_value = KYSSPCareReceivers.ONE
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=6",
    )

    def formula(person, period, parameters):
        # §9(1)(c)2 and 3 turn on whether one or both spouses require care.
        category = person("ky_ssp_category", period)
        caretaker = category == category.possible_values.CARETAKER
        spouse = _ssi_spouse_index(person, period.this_year)
        both = caretaker & (spouse >= 0) & caretaker[np.maximum(spouse, 0)]
        return where(both, KYSSPCareReceivers.BOTH, KYSSPCareReceivers.ONE)
