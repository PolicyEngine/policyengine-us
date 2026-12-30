from policyengine_us.model_api import *


class ne_aabd_verified_shelter(Variable):
    value_type = float
    default_value = -1
    unit = USD
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD verified monthly shelter expense for the budget"
    documentation = (
        "Total allowable shelter before the cap, including verified "
        "client or spouse ownership expenses without duplicating escrow "
        "payments. Enter the same total for both eligible spouses. A "
        "negative value uses modeled shelter costs."
    )
    reference = (
        # PDF pages 4-5, 12-13
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=4",
        # PDF pages 119-121
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=119",
    )
