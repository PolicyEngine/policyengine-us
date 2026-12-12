from policyengine_us.model_api import *


class medicare_irmaa_missing_return_status(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    hidden_input = True
    label = "Filing status omitted for this tax unit in a mixed set of returns"
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0601101020"
