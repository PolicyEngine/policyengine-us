from policyengine_us.model_api import *


class ny_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New York TANF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.32",
    )

    def formula(person, period, parameters):
        exempt = person("ny_tanf_earned_income_exempt", period)
        # 18 NYCRR 352.32(e)(3) counts a person's income in their own case.
        separate = person("ny_tanf_has_separate_safety_net_case", period)
        return where(exempt | separate, 0, person("tanf_gross_earned_income", period))
