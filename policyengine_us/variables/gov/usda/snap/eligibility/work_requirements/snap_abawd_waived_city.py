from policyengine_us.model_api import *


class SnapAbawdWaivedCity(Enum):
    NONE = "None"
    BAY_CITY_MI = "Bay City, MI"
    DETROIT_MI = "Detroit, MI"
    EASTPOINTE_MI = "Eastpointe, MI"
    FLINT_MI = "Flint, MI"
    JACKSON_MI = "Jackson, MI"
    SAGINAW_MI = "Saginaw, MI"
    CAMDEN_NJ = "Camden, NJ"


class snap_abawd_waived_city(Variable):
    value_type = Enum
    possible_values = SnapAbawdWaivedCity
    default_value = SnapAbawdWaivedCity.NONE
    entity = Household
    definition_period = YEAR
    label = "City with its own SNAP time limit waiver"
    documentation = (
        "Choose the city if the household lives inside its limits. The model "
        "applies the waiver only in the months it runs. Leave this at NONE "
        "elsewhere, including in the rest of the same county."
    )
    reference = "https://uscode.house.gov/us/usc/t7/s2015/#o-4"
