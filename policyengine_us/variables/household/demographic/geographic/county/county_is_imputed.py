from policyengine_us.model_api import *


class county_is_imputed(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "County was imputed during dataset geography reconciliation"
    hidden_input = True
