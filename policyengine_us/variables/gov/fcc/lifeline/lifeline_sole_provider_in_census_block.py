from policyengine_us.model_api import *


class lifeline_sole_provider_in_census_block(Variable):
    value_type = bool
    entity = Household
    label = "Lifeline provider is the only Lifeline provider in the census block"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403#a_2_v"
