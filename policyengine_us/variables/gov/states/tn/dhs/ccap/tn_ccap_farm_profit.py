from policyengine_us.model_api import *


class tn_ccap_farm_profit(Variable):
    value_type = float
    entity = Person
    label = "Tennessee CCAP profit from farming"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.TN
    reference = "https://www.tn.gov/content/dam/tn/human-services/documents/CCDF%20State%20Plan%20FFY%202025-2027%20Tennessee.pdf#page=31"

    def formula(person, period, parameters):
        return max_(person("farm_operations_income", period), 0)
