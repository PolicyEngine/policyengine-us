from policyengine_us.model_api import *


class ga_dca_hap_redetermination_date(Variable):
    value_type = date
    entity = Household
    label = "Most recent interim determination of the Georgia DCA payment standard"
    documentation = (
        "Effective date of an additional reexamination or qualifying gross- "
        "rent increase during this contract. Regular reexaminations default "
        "to the contract anniversary."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    reference = "https://www.law.cornell.edu/cfr/text/24/982.505#c"
