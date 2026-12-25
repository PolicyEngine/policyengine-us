from policyengine_us.model_api import *


class ny_safety_net_assistance_for_benefits(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York Safety Net Assistance included in benefits"
    definition_period = YEAR
    unit = USD
    # Direct inputs bypass defined_for, so apply the state gate to the total.
    defined_for = StateCode.NY
    adds = ["ny_safety_net_assistance"]
    reference = "https://www.nysenate.gov/legislation/laws/SOS/159"
