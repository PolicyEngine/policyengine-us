from policyengine_us.model_api import *


class ga_pathways_activity_hours_was_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Whether the household reported Georgia Pathways activity hours"
    hidden_input = True
    reference = "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/"
