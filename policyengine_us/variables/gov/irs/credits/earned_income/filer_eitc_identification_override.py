from policyengine_us.model_api import *


class filer_eitc_identification_override(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    default_value = -1
    label = "Partial input for filer EITC identification"
    documentation = "Stores a supplied identification result as 0 or 1. The value -1 means the tax unit supplied no result for this year."

    def formula(tax_unit, period, parameters):
        # An identification result supplied for one return does not carry forward.
        return -1
