from policyengine_us.model_api import *


class snap_farm_rent_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP farm rental income"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # farm_rent_income is Form 4835 rent from a landowner who does not
        # materially participate in the farm. 7 CFR 273.9(b)(1)(ii) makes
        # owning rental property a self-employment enterprise, and 7 U.S.C.
        # 2014(d)(9) and 7 CFR 273.11(a)(2)(ii) offset self-employment
        # losses against other household income only for self-employed
        # farmers, so a farm rent loss is floored at zero.
        return max_(person("farm_rent_income", period), 0)
