from policyengine_us.model_api import *


class unadjusted_basis_qualified_property(Variable):
    value_type = float
    entity = Person
    label = "Unadjusted basis for qualified property"
    unit = USD
    quantity_type = STOCK
    documentation = "Share of unadjusted basis upon acquisition of all property held by qualified pass-through businesses."
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#b-6"
