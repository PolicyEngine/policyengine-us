from policyengine_us.model_api import *


class own_children_in_household(Variable):
    value_type = int
    entity = Person
    label = "Count of one's own children in the household"
    definition_period = YEAR
    documentation = (
        "For DC child care subsidies (CCSP), if your child is less than 15 "
        "years younger than you, enter your person_id as the child's "
        "parent_1_id or parent_2_id. The age gaps used to interpret a count "
        "are assumptions, not eligibility rules. "
        "For Georgia CAPS, if a second parent is less than 15 years older "
        "than the child, enter that parent's person_id on the child or "
        "that parent's own child count."
    )
