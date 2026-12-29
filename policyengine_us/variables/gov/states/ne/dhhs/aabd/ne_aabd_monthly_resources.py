from policyengine_us.model_api import *


class ne_aabd_monthly_resources(Variable):
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD Available resources including deemed amounts"
    value_type = float
    unit = USD
    quantity_type = STOCK
    default_value = -1
    documentation = "Report individual countable assets including nonexempt equity and deemed resources. Negative uses modeled balances."
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=26"
