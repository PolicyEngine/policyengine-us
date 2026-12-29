from policyengine_us.model_api import *


class ak_ui_qualifying_children(Variable):
    documentation = """
    Enter the number of qualifying children for this claimant, including
    court-appointed wards. Any nonnegative count, including zero, replaces
    the estimate before the three-child cap, even when a ward is grouped
    with a spouse. A married ward does not qualify under Benefit Policy
    Manual, Miscellaneous 120. Leave at -1 to count unmarried children
    under 18 using parent links and tax dependents. Separation, the child's
    own married filing status or a spouse in the marital unit indicates
    marriage. A pair consisting of a dependent and their claiming filer
    or siblings sharing a nonzero parent ID does not establish marriage.
    Without parent IDs, a positive own_children_in_household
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
