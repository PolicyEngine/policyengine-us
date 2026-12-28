from policyengine_us.model_api import *


class me_tanf_cash_gifts(Variable):
    value_type = float
    entity = Person
    label = "Cash gifts reported by month for Maine TANF"
    documentation = (
        "Report gifts in the month received. Use annual financial assistance "
        "only for gifts that are not reported by month."
    )
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
    )
    definition_period = MONTH
    unit = USD
    # An entry counts in its own month only.
    calculate_output = calculate_output_add


def cash_gift_receipts(person, period):
    annual_share = max_(person("financial_assistance", period), 0)
    reported_gifts = "me_tanf_cash_gifts"
    if has_input_for_period(person.simulation, reported_gifts, period):
        return annual_share + max_(person(reported_gifts, period), 0)
    return annual_share
