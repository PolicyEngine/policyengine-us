from policyengine_us.model_api import *


class second_business_unadjusted_basis_property(Variable):
    value_type = float
    entity = Person
    label = "Unadjusted basis of a second business's qualified property"
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Enter the second business's share of unadjusted_basis_qualified_property. "
        "Keep the total in that entry. Use only for businesses outside the "
        "specified service category. Leave zero for one business or aggregation "
        "under Reg. 1.199A-4. For three or more businesses, the entered share "
        "and the remainder each represent a group sharing one limit."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#b-2"
