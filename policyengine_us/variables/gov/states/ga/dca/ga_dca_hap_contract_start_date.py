from policyengine_us.model_api import *


class ga_dca_hap_contract_start_date(Variable):
    value_type = date
    entity = Household
    label = "Start date of the Georgia DCA housing assistance payments contract"
    documentation = (
        "The start of the current HAP contract for this unit. Without a "
        "contract date the model uses the published new-contract rate."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    reference = "https://www.law.cornell.edu/cfr/text/24/982.505#c"
