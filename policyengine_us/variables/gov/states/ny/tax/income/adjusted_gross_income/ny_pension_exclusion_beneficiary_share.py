from policyengine_us.model_api import *


class ny_pension_exclusion_beneficiary_share(Variable):
    value_type = float
    entity = Person
    label = "Beneficiary's share of a decedent's New York pension exclusion"
    unit = "/1"
    documentation = (
        "Enter the available fraction of the deceased worker's $20,000 "
        "exclusion. Subtract what the worker used in the year of death, "
        "then multiply the remainder by your beneficiary fraction (1 if "
        "sole, 0.25 for four equal shares). Before the worker would reach "
        "59 1/2 enter 0. In that year limit the result to payments received "
        "after that birthday. If only some inherited payments qualify, "
        "limit the result to that qualifying amount. "
        "Divide by $20,000. Three $4,000 payments all "
        "after the birthday give 0.6 if the full allowance remains. Enter "
        "0 if exhausted. Without an entry (-1), your own age decides for "
        "all income. Enter ny_inherited_pension_income too if ownership "
        "is unclear."
    )
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.NY
    # 2025 Form IT-201-I, line 29, "Beneficiaries"
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10"
