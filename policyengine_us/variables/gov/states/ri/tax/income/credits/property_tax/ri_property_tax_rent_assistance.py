from policyengine_us.model_api import *


class ri_property_tax_rent_assistance(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island rent paid from cash public assistance"
    documentation = (
        "Enter only cash assistance spent on rent still included in rent "
        "after housing subsidies have been removed."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-16.htm"
    )
