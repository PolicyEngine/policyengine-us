from policyengine_us.model_api import *


class hi_tanf_independent_minor_parent(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF independent minor parent"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=5",
    )
    defined_for = StateCode.HI
    documentation = "A parent under age 18 applying or receiving assistance as household head or their spouse or common-law spouse."
