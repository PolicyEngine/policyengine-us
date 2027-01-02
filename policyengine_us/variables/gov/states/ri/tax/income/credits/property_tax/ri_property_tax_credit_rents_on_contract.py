from policyengine_us.model_api import *


class ri_property_tax_credit_rents_on_contract(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Rents on a separate contract for Rhode Island property tax relief"
    documentation = (
        "Set for a tax unit that lives in the home as a tenant, roomer or "
        "boarder on a contract of its own. Its income, housing costs and "
        "members then count apart from the rest of the home."
    )
    definition_period = YEAR
    # R.I. Gen. Laws § 44-33-3(5).
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
