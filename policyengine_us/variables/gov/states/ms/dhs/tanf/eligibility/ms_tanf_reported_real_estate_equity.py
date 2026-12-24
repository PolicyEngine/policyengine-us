from policyengine_us.model_api import *


class ms_tanf_reported_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF reported countable non-home real estate equity"
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    defined_for = StateCode.MS
    default_value = -1
    documentation = (
        "Report the assistance unit's available non-exempt equity for the month, "
        "including rental property away from the home tract. Sum each parcel's "
        "nonnegative net equity at the unit's ownership share, after verified "
        "legal debt. Exclude the occupied home, an occupied rental on the home "
        "tract, assets of a farming operation, property titled solely to an "
        "excluded SSI parent, all property of a child on SSI, inaccessible "
        "property such as probate, and property exempt during a qualifying "
        "good-faith effort to sell. Include a minor's real estate only if it "
        "meets the manual's separate availability test (PDF p. 428). Of an "
        "unrelated adult's property, include only what that adult makes "
        "available. Of a stepparent's, include what the stepparent makes "
        "available to the children and the spouse's share, up to half, of what "
        "the couple gained since marriage. Report zero when none of the unit's "
        "property counts. The default of -1 means unreported. Without a report, "
        "the unit counts the annual household_other_real_estate_equity, floored "
        "at zero, only if ms_tanf_household_is_one_case, and otherwise zero. "
        "That amount is an estimate, because a household total doesn't show who "
        "owns the property. Rental equity never counts without a report. A "
        "report keeps its amount until the next month in which any unit reports, "
        "so supply every reporting unit's amount in each such month. Property "
        "doesn't count before July 2019."
    )
    # PDF pages 402-403, 407, 411, 415, 420-421, 428-429, 472
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=402"
