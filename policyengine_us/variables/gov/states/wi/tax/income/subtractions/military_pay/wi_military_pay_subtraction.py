from policyengine_us.model_api import *


class wi_military_pay_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin armed forces pay subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/56",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/57m",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=8",
    )
    adds = ["wi_military_pay_subtraction_person"]
