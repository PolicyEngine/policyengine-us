from policyengine_us.model_api import *


class ar_tea_countable_vehicle_value(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA countable vehicle value"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    documentation = (
        "Market value, on the first day of the month, of every vehicle except the "
        "one worth the most. Include the vehicles of the assistance unit and those "
        "of a parent or stepparent who lives with the child but is outside the "
        "unit, unless that parent receives SSI. When not entered, no vehicle "
        "counts, because the household's vehicle count and total value don't show "
        "whose the vehicles are or what each is worth."
    )
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52659&subChapterID=230&subPartID=7992&titleID=20",
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-12.1.24.pdf#page=71",
    )
    defined_for = StateCode.AR
