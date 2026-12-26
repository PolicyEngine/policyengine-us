from policyengine_us.model_api import *


class ne_liheap_received_dhhs_air_conditioner(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Received an air conditioner from Nebraska DHHS within four years"
    documentation = (
        "Whether this person received an air conditioner from the Nebraska "
        "Department of Health and Human Services within the four years before "
        "the date the household applied for energy assistance. It is one of the "
        "four ways a household member qualifies the household for Nebraska "
        "LIHEAP cooling."
    )
    defined_for = StateCode.NE
    # 476 NAC 2-003(D)
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20(06-26-2022).pdf/1747#page=3"
