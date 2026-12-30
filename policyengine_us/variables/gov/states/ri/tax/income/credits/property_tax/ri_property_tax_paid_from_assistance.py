from policyengine_us.model_api import *


class ri_property_tax_paid_from_assistance(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax paid from cash public assistance"
    documentation = (
        "Amount included in the tax unit's real estate taxes that was paid "
        "with cash public assistance during the claim year."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-16.htm"
    )
