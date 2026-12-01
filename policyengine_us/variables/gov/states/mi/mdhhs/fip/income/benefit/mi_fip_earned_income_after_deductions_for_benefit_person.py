from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip.income._budget import (
    countable_gross_earned_income,
    worksheet_amount,
)


class mi_fip_earned_income_after_deductions_for_benefit_person(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP earned income after deductions for benefit per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=3",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/518.pdf#page=5",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/520.pdf#page=4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.income
        gross_earned = countable_gross_earned_income(person, period, p)

        # BEM 518 Page 5 - "Issuance Earned Income Disregard"
        # BEM 520 Section D - Issuance Test (for benefit calculation)
        # "Deduct $200 from each person's countable earnings. Then deduct an
        # additional 50 percent of each person's remaining earnings."

        # This is used for BENEFIT CALCULATION for ALL recipients
        # (both new applicants and enrolled recipients use 50% for benefits)

        # Step 1: Deduct $200 from this person's earnings
        flat_deduction = p.disregard.flat
        remainder = max_(gross_earned - flat_deduction, 0)

        # Step 2: Deduct 50% of remainder (for benefit calculation)
        percent_deduction = worksheet_amount(remainder * p.disregard.ongoing_rate, p)

        # Step 3: Countable income (cannot be negative)
        # "The total disregard cannot exceed countable earnings" - BEM 518
        return max_(gross_earned - flat_deduction - percent_deduction, 0)
