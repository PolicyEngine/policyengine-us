from policyengine_us.model_api import *


class ne_adc_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Nebraska ADC assistance unit size"
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223"
    defined_for = StateCode.NE
    adds = ["ne_adc_unit_member"]
