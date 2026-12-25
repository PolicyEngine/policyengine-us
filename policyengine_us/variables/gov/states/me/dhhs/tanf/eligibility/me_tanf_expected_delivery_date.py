from policyengine_us.model_api import *


class me_tanf_expected_delivery_date(Variable):
    value_type = date
    entity = Person
    label = "Medically substantiated expected delivery date for Maine TANF"
    definition_period = MONTH
    default_value = date.min
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
