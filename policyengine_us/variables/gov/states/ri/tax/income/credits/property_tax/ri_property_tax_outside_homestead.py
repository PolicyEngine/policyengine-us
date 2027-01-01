from policyengine_us.model_api import *


class ri_property_tax_outside_homestead(Variable):
    value_type = float
    entity = TaxUnit
    label = "Property tax outside the Rhode Island homestead"
    documentation = (
        "Amount included in the tax unit's real estate taxes that is for "
        "another property than the Rhode Island home, such as a cottage or a "
        "rented-out house. Two homes lived in one after the other during the "
        "year both count as the home. Leave out an amount that is entered as "
        "paid from cash public assistance."
    )
    unit = USD
    definition_period = YEAR
    # R.I. Gen. Laws § 44-33-3(8).
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
