from policyengine_us.model_api import *


class ma_ccfa_lottery_monthly_installments(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts CCFA monthly lottery installment income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Gross recurring lottery income expressed as a monthly amount from "
        "the verified installment schedule for this authorization. Enter "
        "the monthly equivalent in each month covered by the schedule. "
        "Report one-time lottery payments on their dates of receipt."
    )
    reference = "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=39"

    def formula(person, period, parameters):
        return 0
