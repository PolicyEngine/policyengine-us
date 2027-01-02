from policyengine_us.model_api import *


class commissioned_corps_retirement_income(Variable):
    value_type = float
    entity = Person
    label = "NOAA and Public Health Service commissioned corps retirement income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The part of military_retirement_income marked as from the commissioned "
        "corps of the National Oceanic and Atmospheric Administration or the "
        "Public Health Service. The two corps are uniformed services but not "
        "armed forces, so some state exclusions for military retirement don't "
        "cover their pay. military_retirement_pay_is_armed_forces marks a "
        "person's own pay, and military_retirement_pay_survivors_is_armed_forces "
        "marks a survivor annuity. A total entered without the two amounts "
        "doesn't show its source and counts as armed forces income."
    )
    reference = "https://uscode.house.gov/us/usc/t10/s101/"

    def formula(person, period, parameters):
        own_pay = person("military_retirement_pay", period) * ~person(
            "military_retirement_pay_is_armed_forces", period
        )
        survivor_pay = person("military_retirement_pay_survivors", period) * ~person(
            "military_retirement_pay_survivors_is_armed_forces", period
        )
        # Federal gross income counts each source at no less than zero.
        total = max_(0, person("military_retirement_income", period))
        return min_(total, max_(0, own_pay + survivor_pay))
