from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    benefits_already_paid,
)
from policyengine_us.variables.gov.states.ut.dws.unemployment_insurance._continuing_claim import (
    continues_last_years_claim,
)


class ut_ui_benefits_already_paid(Variable):
    documentation = """
    What Utah paid on the claim before January 1 of this year. The maximum benefit
    amount is a total for the benefit year (Utah Code § 35A-4-401(4)), so ut_ui takes
    this off it. It is zero for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank.

    For a claim that began earlier, with a negative start day, it is the amount
    entered in unemployment_insurance_benefits_already_paid. If none is entered, it
    is the model's own benefit for the year before, when that year's inputs describe
    the same claim: start days less than 52 weeks apart, weeks_unemployed above zero,
    and an earlier paid benefit year, if this year's inputs have one. Otherwise it is
    zero, and the claim gets a whole maximum.
    """

    value_type = float
    entity = Person
    label = "Utah UI paid on the claim before this year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
    )

    def formula(person, period, parameters):
        return benefits_already_paid(
            person,
            period,
            continues_last_years_claim(person, period),
            read_benefit=lambda claims: person("ut_ui", period.last_year),
            already_paid="ut_ui_benefits_already_paid",
            entered="unemployment_insurance_benefits_already_paid",
        )
