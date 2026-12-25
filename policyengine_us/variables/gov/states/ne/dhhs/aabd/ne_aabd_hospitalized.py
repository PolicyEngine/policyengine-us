from policyengine_us.model_api import *


class ne_aabd_hospitalized(Variable):
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD Hospitalized during incarceration"
    value_type = bool
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=7"
