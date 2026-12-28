from policyengine_us.model_api import *


class ga_pathways_activity_hours_reported_value(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    unit = "hour"
    label = "Reported Georgia Pathways activity hours"
    hidden_input = True
    reference = "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/"
