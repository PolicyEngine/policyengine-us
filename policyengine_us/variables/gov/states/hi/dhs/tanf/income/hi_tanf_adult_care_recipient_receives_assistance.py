from policyengine_us.model_api import *


class hi_tanf_adult_care_recipient_receives_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Adult receiving care receives Hawaii TANF financial assistance"
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=5"
    defined_for = StateCode.HI
