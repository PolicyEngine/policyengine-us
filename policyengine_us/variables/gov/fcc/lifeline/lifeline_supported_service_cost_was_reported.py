from policyengine_us.model_api import *


class lifeline_supported_service_cost_was_reported(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the household reported Lifeline service charge"
    hidden_input = True
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403#b_1"
