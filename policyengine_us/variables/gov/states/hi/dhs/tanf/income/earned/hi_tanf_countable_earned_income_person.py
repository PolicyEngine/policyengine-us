from policyengine_us.model_api import *


class hi_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions

        gross_earned = person("hi_tanf_gross_earned_income_person", period)

        # Step 1: Apply 20% standard deduction
        after_standard = gross_earned * (1 - p.standard_rate)

        # Step 2: Apply $200 flat rate deduction (per person)
        after_flat = max_(after_standard - p.flat_amount, 0)

        # Use the first 24 months' disregard for the grant calculation.
        return after_flat * (1 - p.eidr_rate)
