from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    benefits_already_paid,
)
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._continuing_claim import (
    continues_last_years_claim,
)


class sd_ui_benefits_already_paid(Variable):
    documentation = """
    What South Dakota paid on the claim before January 1 of this year. The maximum
    benefit amount is a total for the claim (SDCL § 61-6-8), so sd_ui takes this off
    it. It is zero for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank.

    For a claim that began earlier, with a negative start day, it is the amount
    entered in unemployment_insurance_benefits_already_paid. If none is entered, it
    is the model's own benefit for the year before, when that year's inputs describe
    the same claim: South Dakota as the state, start days less than 52 weeks apart and
    weeks_unemployed above zero. A claimant who falls short of
    sd_ui_meets_requalifying_test also needs the earlier benefit year entered for last
    year. Otherwise it is zero, and the claim gets a whole maximum.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI paid on the claim before this year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-8.html",
        "https://sdlegislature.gov/api/Statutes/61-1.html?all=true",
    )

    def formula(person, period, parameters):
        return benefits_already_paid(
            person,
            period,
            continues_last_years_claim(person, period),
            read_benefit=lambda claims: person("sd_ui", period.last_year),
            already_paid="sd_ui_benefits_already_paid",
            entered="unemployment_insurance_benefits_already_paid",
        )
