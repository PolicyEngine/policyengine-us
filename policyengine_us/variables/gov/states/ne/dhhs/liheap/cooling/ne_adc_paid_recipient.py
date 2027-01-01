from policyengine_us.model_api import *


class ne_adc_paid_recipient(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = -1
    label = "Nebraska ADC paid grant recipient status"
    documentation = (
        "For a household reporting paid TANF, enter 1 for a person covered "
        "by the month's paid ADC grant or 0 for a person outside it. Leave "
        "blank to use ADC unit membership. Report withheld grants separately."
    )
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20(06-26-2022).pdf/1747#page=2"
