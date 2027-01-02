from policyengine_us.model_api import *


class ne_aabd_essential_person_income(Variable):
    value_type = float
    default_value = -1
    unit = USD
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD available monthly income of this essential person"
    documentation = (
        "On the approved helper, enter monthly income available after "
        "exclusions, including countable earnings. Enter zero if none "
        "is available and identify the client separately. A negative value "
        "uses modeled unearned income without a general disregard."
    )
    reference = (
        # PDF pages 6-7
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=6",
        # PDF pages 125-126
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=125",
    )
