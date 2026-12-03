from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    person_earned_income,
)


class mi_fip_earned_income_after_deductions_for_eligibility_person(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP earned income after deductions for eligibility per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=3",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/518.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/520.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income
        return person_earned_income(person, period, p, p.disregard.initial_rate)
