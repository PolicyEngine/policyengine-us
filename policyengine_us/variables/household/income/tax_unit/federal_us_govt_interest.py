from policyengine_us.model_api import *


class federal_us_govt_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "U.S. government interest included in federal AGI"
    unit = USD
    definition_period = YEAR
    adds = ["federal_us_govt_interest_person"]
