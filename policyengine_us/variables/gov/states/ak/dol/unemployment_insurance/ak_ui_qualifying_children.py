from policyengine_us.model_api import *


class ak_ui_qualifying_children(Variable):
    documentation = """
    Enter the number of qualifying children for this claimant, including
    legal wards. Zero means none. Leave at -1 to use parent links and
    tax-unit dependents. The allowance covers at most three children.
    """
    value_type = int
    entity = Person
    label = "Alaska UI qualifying children"
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.AK
    reference = "https://www.akleg.gov/basis/statutes.asp#23.20.350"
