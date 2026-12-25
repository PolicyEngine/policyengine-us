from policyengine_us.model_api import *


class ar_tea_highest_vehicle_value(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA highest vehicle market value"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    documentation = (
        "Highest market value of any vehicle owned by the TEA assistance unit "
        "on the first day of the month. Supply with ar_tea_total_vehicle_value. "
        "Enter zero if there are no vehicles. The default of -1 means unreported."
    )
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52659&subChapterID=230&subPartID=7992&titleID=20"
