from policyengine_us.model_api import *


class medicare_irmaa_missing_return_status(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    hidden_input = True
    label = "Filing status omitted for this tax unit in a mixed set of returns"
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0601101020"

    def formula(tax_unit, period, parameters):
        # A formula stops one year's marker from carrying into later years.
        return False
