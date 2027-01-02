from policyengine_us.model_api import *


class ny_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "New York TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.32"

    def formula(person, period, parameters):
        # 18 NYCRR 352.32(e)(3) counts a person's income in their own case.
        separate = person("ny_tanf_has_separate_safety_net_case", period)
        return where(separate, 0, person("tanf_gross_unearned_income", period))
