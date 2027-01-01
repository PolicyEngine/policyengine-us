from policyengine_us.model_api import *


class ri_property_tax_credit_elected(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Household chose this tax unit for Rhode Island property tax relief"
    documentation = (
        "Set for the tax unit of the claimant agreed on by the household "
        "or designated by the tax administrator."
    )
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
