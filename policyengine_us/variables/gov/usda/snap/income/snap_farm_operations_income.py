from policyengine_us.model_api import *


class snap_farm_operations_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP farm operations income"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(2)(iii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # Floor losses at zero until we model the required offset (#9673).
        # Schedule F profit is already net of costs, so skip the state's
        # flat expense deduction. It can differ from SNAP net income both ways:
        # Schedule F deducts depreciation, disallowed by 273.11(b)(2)(iii),
        # but not principal payments on farm property and equipment, allowed
        # by 273.11(b)(1).
        return max_(person("farm_operations_income", period), 0)
