from policyengine_us.model_api import *


class alimony_expense(Variable):
    value_type = float
    entity = Person
    label = "Alimony expense"
    unit = USD
    documentation = (
        "Alimony and separate maintenance paid under a divorce or separation "
        "instrument, whatever its date. Voluntary payments beyond the "
        "instrument are not included."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.alimony_income_per_capita"
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleA-chap1-subchapB-partII-sec71.htm"
