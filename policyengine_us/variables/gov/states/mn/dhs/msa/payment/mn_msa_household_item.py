from policyengine_us.model_api import *


class MNMSAHouseholdItem(Enum):
    NONE = "No covered item"
    TWIN_BED = "Complete twin bed"
    FULL_BED = "Complete full bed"
    TWIN_MATTRESS_OR_BOX_SPRING = "Twin mattress or box spring"
    FULL_MATTRESS_OR_BOX_SPRING = "Full mattress or box spring"
    BED_FRAME = "Twin or full bed frame"
    BEDDING = "Bedding"
    CHEST_OF_DRAWERS = "Chest of drawers"
    CHILD_CAR_SEAT = "Child car seat"
    CLOTHES_DRYER = "Clothes dryer"
    STOVE = "Cooking stove or range"
    COUCH = "Couch"
    CRIB_AND_MATTRESS = "Crib and mattress"
    HIGH_CHAIR = "High chair"
    KITCHEN_CHAIR = "Kitchen chair"
    KITCHEN_TABLE = "Kitchen table"
    LAMP = "Lamp"
    LAYETTE = "Layette"
    LIVING_ROOM_CHAIR = "Living room chair"
    LIVING_ROOM_TABLE = "Living room table"
    REFRIGERATOR = "Refrigerator"
    WASHING_MACHINE = "Washing machine"
    WATER_HEATER = "Water heater"


class mn_msa_household_item(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid furnishing or appliance requested"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSAHouseholdItem
    default_value = MNMSAHouseholdItem.NONE
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128737",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129633",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002309&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Enter one necessary, approved item in the payment month. Report a shared "
        "expense once. A complete bed includes the mattress and frame."
    )
