from policyengine_us.model_api import *


class AKHAPWoodCoalSource(Enum):
    PURCHASED = "Purchased wood or coal"
    SELF_HARVESTED = "Self-harvested wood or coal"
    PELLETS = "Wood pellets"


class ak_hap_wood_coal_source(Variable):
    value_type = Enum
    possible_values = AKHAPWoodCoalSource
    default_value = AKHAPWoodCoalSource.PURCHASED
    entity = SPMUnit
    definition_period = YEAR
    label = "Alaska HAP wood or coal heating fuel source"
    documentation = "How a household whose heating_type is WOOD or COAL obtains that fuel. Alaska pays self-harvested wood or coal, purchased wood or coal, and wood pellets at different shares of community oil points. PELLETS applies with heating_type WOOD; a COAL household that sends PELLETS takes the purchased factor. A self-harvesting household reports its harvest costs, such as chainsaws, blades, chainsaw fuel and gasoline to haul the wood or coal, in wood_expense or coal_expense; these costs count toward the annual heating cost that must exceed $200. The input has no effect for other heating types."
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.44.010&secEnd=7.44.9001",
        "http://dpaweb.hss.state.ak.us/manuals/HAP/3004/3004-5_grant_computation.htm",
        # PDF pages 23, 36-37
        "https://liheapch.acf.gov/docs/2027/state-plans/AK_Plan_2027.pdf#page=23",
    )
    defined_for = StateCode.AK
