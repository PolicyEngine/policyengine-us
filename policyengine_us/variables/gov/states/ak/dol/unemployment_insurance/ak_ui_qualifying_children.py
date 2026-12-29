from policyengine_us.model_api import *


class ak_ui_qualifying_children(Variable):
    documentation = """
    Enter the number of qualifying children for this claimant, including
    court-appointed wards. Any nonnegative count, including zero, replaces
    the estimate before the three-child cap. Leave at -1 to count unmarried
    children under 18 using parent links and tax dependents. The child's
    marital unit and own filing roles indicate marriage, not the parents'
    joint filing. Without parent ids, a positive own_children_in_household
    total can cover additional children on another return only when the
    number eligible is clear. Enter the total for unrecorded guardianship
    or children missed by both the links and the household count.
    """
    value_type = int
    entity = Person
    label = "Alaska UI qualifying children"
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.AK
    reference = "https://www.akleg.gov/basis/statutes.asp#23.20.350"
