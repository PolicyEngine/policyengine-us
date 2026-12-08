from policyengine_us.model_api import *


class rooms(Variable):
    value_type = int
    entity = Household
    label = "Rooms"
    documentation = (
        "Number of rooms in the dwelling, such as living rooms, kitchens, "
        "dining rooms, bedrooms, family rooms and dens. Excludes bathrooms, "
        "hallways, entryways, unfinished basements, porches, closets and "
        "unheated attics. Zero means the room count is not reported."
    )
    definition_period = YEAR
