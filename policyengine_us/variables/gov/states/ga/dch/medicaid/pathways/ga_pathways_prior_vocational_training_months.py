from policyengine_us.model_api import *


class ga_pathways_prior_vocational_training_months(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    unit = "month"
    label = "Prior months credited toward the Georgia Pathways vocational training lifetime limit"
    documentation = "Enter the number of months used before the current benefit month."
    reference = "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=18"
