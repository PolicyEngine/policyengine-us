from policyengine_us.model_api import *


class snap_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Unearned SNAP rental income"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # 7 CFR 273.9(b)(1)(ii) makes owning rental property a
        # self-employment enterprise, and 7 U.S.C. 2014(d)(9) and 7 CFR
        # 273.11(a)(2)(ii) offset self-employment losses against other
        # household income only for self-employed farmers, so a rental loss
        # is floored at zero. rental_income already nets a person's rental
        # properties. It is a tax figure: it deducts depreciation, which
        # 273.11(b)(2)(iii) disallows, but not principal payments on
        # income-producing real estate, which 273.11(b)(1) allows, so it can
        # differ from SNAP net rent in either direction, and a tax loss does
        # not imply a SNAP loss.
        rent = person("rental_income", period)
        return max_(rent - person("snap_earned_rental_income", period), 0)
