from policyengine_us.model_api import *


class able_contributions_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level ABLE contributions"
    documentation = (
        "Contributions each person made to an ABLE account. The saver's "
        "credit (26 U.S.C. 25B(d)(1)) allows only contributions to the "
        "person's own account as designated beneficiary. If any amount went "
        "to another beneficiary, report the own-account share separately in "
        "savers_credit_own_able_contributions. Keep the full amount here. "
        "Arizona and Colorado subtract ABLE contributions through "
        "able_contributions; Connecticut sums this input over the head and "
        "spouse only."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s25B/#d-1"
    unit = USD
    definition_period = YEAR
