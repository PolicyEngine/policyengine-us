from policyengine_us.model_api import *


class ne_aabd_monthly_unearned_income(Variable):
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD Available unearned income"
    value_type = float
    unit = USD
    default_value = -1
    documentation = "Include applicable parent or sponsor allocations and only amounts available this month. Negative uses annual sources."
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=37"
