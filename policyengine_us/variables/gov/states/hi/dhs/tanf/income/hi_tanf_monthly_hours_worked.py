from policyengine_us.model_api import *


class hi_tanf_monthly_hours_worked(Variable):
    value_type = float
    entity = Person
    label = "Hours worked in the month for Hawaii TANF"
    unit = "hour"
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=6"
    defined_for = StateCode.HI
