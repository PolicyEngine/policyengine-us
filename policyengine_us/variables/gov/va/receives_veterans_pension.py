from policyengine_us.model_api import *


class receives_veterans_pension(Variable):
    value_type = bool
    entity = Person
    label = "Receives the Veterans Pension or Survivors Pension"
    documentation = (
        "Whether the person receives the needs-based Veterans Pension "
        "(38 U.S.C. 1521) or Survivors Pension (38 U.S.C. 1541 for surviving "
        "spouses, 38 U.S.C. 1542 for surviving children), as reported. "
        "veterans_benefits pools every VA payment, including disability "
        "compensation, so it can't stand in for these pensions. "
        "When true, SSI and supplements that follow it treat veterans_benefits "
        "as this pension and apply no $20 general exclusion to it. "
        "Aid and Attendance, housebound allowances and payments for unreimbursed "
        "medical costs are not income for SSI (POMS SI 00830.302 B.2), but the "
        "model still counts them if included in veterans_benefits."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.law.cornell.edu/uscode/text/38/1521",
        "https://www.law.cornell.edu/uscode/text/38/1541",
        "https://www.law.cornell.edu/uscode/text/38/1542",
    )
