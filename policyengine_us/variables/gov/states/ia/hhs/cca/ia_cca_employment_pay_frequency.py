from policyengine_us.model_api import *


class IACCAEmploymentPayFrequency(Enum):
    UNSPECIFIED = "Unspecified"
    WEEKLY = "Weekly"
    BIWEEKLY = "Every two weeks"
    SEMIMONTHLY = "Twice a month"
    MONTHLY = "Once a month"


class ia_cca_employment_pay_frequency(Variable):
    value_type = Enum
    entity = Person
    definition_period = YEAR
    label = "Iowa CCA employment pay frequency"
    possible_values = IACCAEmploymentPayFrequency
    default_value = IACCAEmploymentPayFrequency.UNSPECIFIED
    defined_for = StateCode.IA
    documentation = (
        "How often the wages in employment_income are paid. Iowa counts four "
        "weekly or two biweekly paychecks as a month's wages. The year's wages "
        "stand for 52 weekly or 26 biweekly paychecks of the same size. For "
        "pay once or twice a month, a month is a twelfth of the year's wages. "
        "Without the entry, the model assumes weekly pay from July 2022 "
        "through June 2024 and counts a twelfth of the year's wages in other "
        "months. Enter MONTHLY to count a twelfth in every month, for example "
        "for seasonal work or for several jobs with different paydays."
    )
    # IAC 441-170.2(1)"c"(3) through December 2026, and page 59 of the manual
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/11-11-2026.441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=64",
    )
