from policyengine_us.model_api import *


class ri_rent_outside_homestead(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rent outside the Rhode Island homestead or for tax-exempt premises"
    documentation = (
        "Amount included in the tax unit's rent that is for another place "
        "than the Rhode Island home, or for a home that is legally exempt "
        "from property tax, such as public housing owned by a housing "
        "authority. Leave out an amount that is entered as paid from cash "
        "public assistance."
    )
    unit = USD
    definition_period = YEAR
    # R.I. Gen. Laws § 44-33-3(9).
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
