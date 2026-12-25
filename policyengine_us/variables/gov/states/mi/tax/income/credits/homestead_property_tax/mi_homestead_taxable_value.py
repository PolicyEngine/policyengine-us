from policyengine_us.model_api import *


class mi_homestead_taxable_value(Variable):
    value_type = float
    entity = Person
    label = "Michigan homestead taxable value"
    documentation = (
        "This person's share of the homestead's taxable value for the Michigan "
        "property tax credit, excluding qualifying unoccupied agricultural land. "
        "If omitted, the credit uses this person's assessed property value."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    defined_for = StateCode.MI
    default_value = -1  # Zero is a reported taxable value.
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-520",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-211-27a",
    )
