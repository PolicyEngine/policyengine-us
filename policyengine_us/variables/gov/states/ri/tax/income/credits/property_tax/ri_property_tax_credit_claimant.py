from policyengine_us.model_api import *


class ri_property_tax_credit_claimant(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Household's designated Rhode Island property tax relief claimant"
    documentation = (
        "Set true for the tax unit chosen to claim the household credit. "
        "If no eligible unit with a positive credit is designated, the "
        "largest positive eligible credit is used. Ties go to the first "
        "tax unit head in household order."
    )
    definition_period = YEAR
    defined_for = StateCode.RI
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
