from policyengine_us.model_api import *


class ny_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New York TANF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22"

    def formula(person, period, parameters):
        exempt = person("ny_tanf_earned_income_exempt", period)
        return where(exempt, 0, person("tanf_gross_earned_income", period))
