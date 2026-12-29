from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)


class me_tanf_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF unearned income other than child support per person"
    documentation = (
        "Subtract child support before flooring each person's other unearned "
        "income at zero. A loss cannot reduce earnings or another person's income."
    )
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. IV, Sections D(7) and E(4), PDF pages 7, 9
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=7"
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        gross_unearned = person("me_tanf_gross_unearned_income", period)
        child_support = person("child_support_received", period.this_year) / 12
        income = max_(gross_unearned - child_support, 0)
        return where(counts_income(person, period), income, 0)
