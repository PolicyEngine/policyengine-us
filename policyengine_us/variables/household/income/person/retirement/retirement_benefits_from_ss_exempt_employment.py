from policyengine_us.model_api import *


class retirement_benefits_from_ss_exempt_employment(Variable):
    value_type = float
    entity = Person
    label = "Retirement benefits amount from SS exempt employment"
    unit = USD
    documentation = (
        "Amount of a recipient receive retirement benefits from SS exempt employment"
    )
    reference = "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=18"
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
