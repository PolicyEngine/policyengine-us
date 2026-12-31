from policyengine_us.model_api import *


class OHCCAPEmploymentPayFrequency(Enum):
    UNSPECIFIED = "Unspecified"
    WEEKLY = "Weekly"
    BIWEEKLY = "Every two weeks"
    SEMIMONTHLY = "Twice a month"


class oh_ccap_employment_pay_frequency(Variable):
    value_type = Enum
    entity = Person
    definition_period = YEAR
    label = "Ohio CCAP employment pay frequency"
    possible_values = OHCCAPEmploymentPayFrequency
    default_value = OHCCAPEmploymentPayFrequency.UNSPECIFIED
    defined_for = StateCode.OH
    documentation = (
        "How often the wages in employment_income are paid. The year's wages "
        "stand for 52 weekly, 26 two-weekly or 24 twice-monthly paychecks of "
        "the same size. Leave it out for monthly pay, for several jobs with "
        "different paydays, or if it isn't known. The model then divides the "
        "year's wages by twelve."
    )
    # Paragraph (J)(3) of both rules
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-03_20220227.pdf",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-03_20260801.pdf#page=7",
    )
