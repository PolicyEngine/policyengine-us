from policyengine_us.model_api import *


class own_children_in_household(Variable):
    value_type = int
    entity = Person
    label = "Count of one's own children in the household"
    documentation = (
        "Enter this or a parent id for a parent who is a dependent of somebody "
        "else, such as a mother of 24 who lives with her own mother. Without "
        "it, Washington cash assistance leaves out the income of such a parent "
        "of 21 or older on SSI."
    )
    definition_period = YEAR
