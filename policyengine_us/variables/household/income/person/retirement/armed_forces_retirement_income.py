from policyengine_us.model_api import *


class armed_forces_retirement_income(Variable):
    value_type = float
    entity = Person
    label = "Armed forces retirement income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Military retirement income, a person's own pay and survivor annuities, "
        "without the part marked as from the NOAA or Public Health Service "
        "commissioned corps."
    )
    reference = "https://uscode.house.gov/us/usc/t10/s101/"

    def formula(person, period, parameters):
        total = max_(0, person("military_retirement_income", period))
        return total - person("commissioned_corps_retirement_income", period)
