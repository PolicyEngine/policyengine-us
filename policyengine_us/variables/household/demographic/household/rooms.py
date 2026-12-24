from policyengine_us.model_api import *


class rooms(Variable):
    value_type = int
    entity = Household
    label = "Rooms"
    documentation = (
        "Number of rooms in the dwelling, as the applicable program counts them. "
        "Zero means not reported; programs that need a room count then fall back "
        "to their own approximation, such as one based on bedrooms."
    )
    definition_period = YEAR
