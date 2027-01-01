from policyengine_us.model_api import *


class ri_property_tax_assistance(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax paid from cash public assistance"
    documentation = "Enter only the amount still included in real estate taxes."
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-16.htm"
    )
