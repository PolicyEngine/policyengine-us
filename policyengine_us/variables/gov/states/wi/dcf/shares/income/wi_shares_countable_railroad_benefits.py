from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import railroad_benefits_by_receipt_month


class wi_shares_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Railroad benefits counted by Wisconsin Shares"
    defined_for = StateCode.WI
    reference = (
        # PDF pages 59, 63
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=59",
    )

    def formula(person, period, parameters):
        recurring, _, received = railroad_benefits_by_receipt_month(person, period)
        withheld = person("railroad_benefits_overpayment_withheld", period)
        return max_(recurring + received - max_(withheld, 0), 0)
