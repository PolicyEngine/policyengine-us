from policyengine_us.model_api import *


class ne_adc_qualifying_child_care_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC qualifying out-of-pocket child care costs"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=24"
    documentation = (
        "Enter the monthly amount paid for care needed for education, "
        "training, or employment, up to the ADC agency limit. Include "
        "only care for which the individual or arrangement does not qualify "
        "for Child Care Subsidy or the individual declines that subsidy."
    )
