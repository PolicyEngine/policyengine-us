from policyengine_us.model_api import *


class ak_ui_qualifying_children(Variable):
    documentation = """
    Enter the number of qualifying children for this claimant, including
    court-appointed wards. Any nonnegative count, including zero, replaces
    the estimate before the three-child cap, even when a ward is grouped
    with a spouse. A married ward does not qualify under Benefit Policy
    Manual, Miscellaneous 120. Leave at -1 to count unmarried children
    under 18 using parent links and tax dependents. Separation, a spouse on
    the child's own return or a declared marriage indicates marriage.
    From 2026, list a married 16- or 17-year-old and their spouse (both
    at least 16 and at most three years apart) in a two-person marital
    unit. An inferred dependent role does not cancel that declaration.
    If they share a step-parent ID, put them on their own returns to
    distinguish them from siblings grouped on a parent's return.
    Alternatively enter cohabitating_spouses on their two-person return
    or both single-person returns in one home. A direct parent link or
    explicit dependent role conflicts with this evidence. Separate filing
    status alone is not read here and can overstate a 20-week 2026 claim
    by $480. Enter the correct qualifying count if the facts are ambiguous.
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
