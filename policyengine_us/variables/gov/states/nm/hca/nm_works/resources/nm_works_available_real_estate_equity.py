from policyengine_us.model_api import *


class nm_works_available_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Available nonexempt real estate equity of the New Mexico Works benefit group"
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0510.html",
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/hb0122.pdf#page=6",
    )
    documentation = (
        "Sum the obtainable equity of the benefit group's available nonexempt "
        "parcels at the first moment of the month. Floor equity at zero for "
        "each parcel before summing. Exclude the home, indivisible rental "
        "buildings on contiguous home land, eligible burial plots and property "
        "available only to nonmembers. Include the value available to the group "
        "from joint property. The household's annual balance is insufficient "
        "to identify this amount."
    )
