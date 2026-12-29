from policyengine_us.model_api import *


class savers_credit_own_able_contributions(Variable):
    value_type = float
    entity = Person
    label = "ABLE contributions to the contributor's own account"
    definition_period = YEAR
    unit = USD
    default_value = -1
    documentation = (
        "Amount of able_contributions_person paid to an account for which "
        "the contributor is the designated beneficiary. Enter zero if all "
        "contributions went to other beneficiaries. If omitted (-1), the "
        "saver's credit assumes the full amount went to the person's own account."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s25B/#d-1"
