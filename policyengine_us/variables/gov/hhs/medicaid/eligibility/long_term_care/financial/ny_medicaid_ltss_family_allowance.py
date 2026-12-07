from policyengine_us.model_api import *


class ny_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid LTSS family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = "Monthly dependent family member allowance deducted in a New York chronic-care NAMI calculation under 18 NYCRR §§ 360-4.9(a)(3) and 360-4.10(a)(5)-(6)."
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.9"

    def formula(person, period, parameters):
        return 0
