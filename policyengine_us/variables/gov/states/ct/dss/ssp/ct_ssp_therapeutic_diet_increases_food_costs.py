from policyengine_us.model_api import *


class ct_ssp_therapeutic_diet_increases_food_costs(Variable):
    value_type = bool
    entity = Person
    label = "Therapeutic diet increases the resident's food costs under Connecticut SSP"
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/policy-transmittals/2009/09-19.pdf?rev=6bbd52ca798d4e06b114c87712df6098#page=3"
