from policyengine_us.model_api import *


class me_tanf_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF unearned income other than child support per person"
    documentation = "Each person's unearned income without child support, which is the child's income. A loss stops at zero, so it never lowers anyone else's income."
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. IV, Sections D(7) and E(4), PDF pages 7, 9
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=7"
    # Only the income of people in the assistance unit counts.
    defined_for = "me_tanf_is_assistance_unit_member"

    def formula(person, period, parameters):
        gross_unearned = person("me_tanf_gross_unearned_income", period)
        child_support = person("child_support_received", period)
        return max_(gross_unearned - child_support, 0)
