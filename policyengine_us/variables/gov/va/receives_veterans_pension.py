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
        "SSI excludes veterans_benefits_not_income_for_ssi first. Without "
        "va_pension_income, a true flag treats all remaining veterans_benefits "
        "as pension, with no $20 general exclusion."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.law.cornell.edu/uscode/text/38/1521",
        "https://www.law.cornell.edu/uscode/text/38/1541",
        "https://www.law.cornell.edu/uscode/text/38/1542",
    )
