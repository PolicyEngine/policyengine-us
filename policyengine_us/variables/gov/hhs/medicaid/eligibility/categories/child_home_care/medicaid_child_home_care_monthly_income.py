from policyengine_us.model_api import *


class medicaid_child_home_care_monthly_income(Variable):
    value_type = float
    entity = Person
    label = "Child-only monthly income for Medicaid home care"
    definition_period = YEAR
    unit = USD
    reference = ("https://www.ecfr.gov/current/title-42/section-435.225",)
    documentation = "Monthly amount under the state institutional or TEFRA budgeting method, after applicable exclusions and any permitted trust treatment. Exclude parental income. Use gross countable income where required. A negative value means unknown."
    default_value = -1
