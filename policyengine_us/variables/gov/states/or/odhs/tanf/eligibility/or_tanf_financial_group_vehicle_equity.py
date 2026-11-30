from policyengine_us.model_api import *


class or_tanf_financial_group_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF financial group vehicle equity"
    documentation = (
        "Total available vehicle equity before the exclusion, for the month and "
        "the TANF financial group associated with this SPM unit. Sum the "
        "members' available ownership shares after secured vehicle debt. "
        "Exclude equity owned outside the financial group, including by "
        "SSI cash recipients."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0360.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/rules/461-110-0530.pdf#page=3",
        "https://ch461rules.odhs.oregon.gov/rules/461-140-0020.pdf#page=1",
    )
