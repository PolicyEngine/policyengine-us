from policyengine_us.model_api import *


class medicaid_worker_buy_in_certification_end_date(Variable):
    entity = Person
    value_type = date
    definition_period = MONTH
    default_value = date.min
    label = "Last day of the existing Medicaid worker certification"
    documentation = (
        "For Washington and West Virginia, supply the original award end "
        "date during a break. Where absent, the state approval establishes "
        "that the month is within the original award."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-511-1050",
        "https://bfa.wv.gov/media/40020/download?inline#page=2150",
    )
