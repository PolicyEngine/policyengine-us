from policyengine_us.model_api import *


class hi_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions

        gross_earned = person("hi_tanf_gross_earned_income_person", period)
        return net_earned_income(gross_earned, p, p.eidr_rate)


def net_earned_income(gross_earned, deductions, disregard_rate):
    gross_earned = gross_earned.astype(np.float64)
    standard = np.floor(gross_earned * (deductions.standard_rate * 100) / 100)
    remainder = max_(gross_earned - standard - deductions.flat_amount, 0)
    disregard = np.floor(remainder * (disregard_rate * 100) / 100)
    return remainder - disregard
