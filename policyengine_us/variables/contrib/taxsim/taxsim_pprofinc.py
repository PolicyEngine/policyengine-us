from policyengine_us.model_api import *


class taxsim_pprofinc(Variable):
    value_type = float
    entity = TaxUnit
    label = "SSTB income for the primary taxpayer (TAXSIM)"
    documentation = "Assumed zero."
    unit = USD
    definition_period = YEAR
