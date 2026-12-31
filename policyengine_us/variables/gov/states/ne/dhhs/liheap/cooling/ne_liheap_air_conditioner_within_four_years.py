from policyengine_us.model_api import *


class ne_liheap_air_conditioner_within_four_years(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.NE
    label = "Received an air conditioner from the Nebraska energy assistance program within four years"
    documentation = (
        "Enter true for the member who received an air conditioner from the "
        "Department at most four years before the application date. It counts "
        "from 2023. Without an entry, this route doesn't qualify the household."
    )
    # 476 NAC 2-003(D)
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20(06-26-2022).pdf/1747#page=3"
