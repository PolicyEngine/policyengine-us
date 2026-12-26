from policyengine_us.model_api import *


class ny_pension_exclusion_beneficiary_share(Variable):
    value_type = float
    entity = Person
    label = "Beneficiary's share of a decedent's New York pension exclusion"
    unit = "/1"
    documentation = (
        "Part of a deceased person's $20,000 exclusion that the beneficiary "
        "may use: 1 for the only beneficiary of a person who had reached, or "
        "would have reached, 59 1/2 before the year, 0.25 for one of four "
        "equal ones, less if the decedent's own return for the year used part "
        "of it or the decedent would have reached 59 1/2 only during the "
        "year, and 0 if that return used all of it. The default of -1 means "
        "no entry. Then the age of the deceased spouse decides "
        "(deceased_spouse_age): all of it from 60 at the end of the year."
    )
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.NY
    # 2025 Form IT-201-I, line 29, "Beneficiaries"
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10"
