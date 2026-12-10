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
        "including non-home rental property. Sum each parcel's nonnegative net "
        "equity at the unit's ownership share, after verified legal debt. Exclude "
        "the occupied home, property titled solely to an excluded SSI parent, "
        "inaccessible property such as probate, and property exempt during a "
        "qualifying good-faith effort to sell. An explicit zero excludes all "
        "reported household equity. The default of -1 means unreported. For a "
        "single-unit household, the fallback adds annual other real estate and "
        "rental equity as separate available assets. In a shared household, "
        "the fallback is zero. Supply the countable share for each SPM unit."
    )
    reference = (
        # Miss. Admin. Code tit. 18, pt. 13, ch. 5
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=403",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=407",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=420",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=428",
    )
