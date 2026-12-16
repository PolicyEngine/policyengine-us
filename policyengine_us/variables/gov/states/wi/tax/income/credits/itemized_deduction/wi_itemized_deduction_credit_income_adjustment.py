from policyengine_us.model_api import *


class wi_itemized_deduction_credit_income_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Direct Schedule I income differences for Wisconsin's itemized deduction credit"
    )
    unit = USD
    documentation = (
        "The Schedule I differences in wi_schedule_i_adjustment (Form 1 line "
        "2), which the itemized deduction credit adds to federal adjusted "
        "gross income for its income-based limits."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # AGI-based limits use Form 1 line 3. PDF page 16
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-Inst.pdf#page=16",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleI-Inst.pdf#page=2",
    )
    adds = ["wi_schedule_i_adjustment"]
