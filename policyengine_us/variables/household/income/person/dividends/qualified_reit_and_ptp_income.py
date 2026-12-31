from policyengine_us.model_api import *


class qualified_reit_and_ptp_income(Variable):
    value_type = float
    entity = Person
    label = "REIT and PTP Income"
    unit = USD
    documentation = (
        "REIT and Publicly Traded Partnership Income. Part of the QBID calculation."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s1/#h-11"
    uprating = "calibration.gov.irs.soi.qualified_dividend_income_per_capita"
