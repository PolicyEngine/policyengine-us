from policyengine_us.model_api import *


class va_eap_cooling_wages(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    default_value = -1
    label = "Monthly gross wages reported for Virginia EAP cooling assistance"
    documentation = (
        "Manual C.5.a uses May, June and July gross wages for June, July and "
        "August applications respectively. Zero reports no earnings. A missing "
        "or negative month for any adult earner retains the annual proxy for "
        "the entire household."
    )
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=37",
    )
