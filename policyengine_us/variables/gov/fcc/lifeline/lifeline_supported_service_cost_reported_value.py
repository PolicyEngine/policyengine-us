from policyengine_us.model_api import *


class lifeline_supported_service_cost_reported_value(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Reported Lifeline service charge"
    hidden_input = True
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403#b_1"
