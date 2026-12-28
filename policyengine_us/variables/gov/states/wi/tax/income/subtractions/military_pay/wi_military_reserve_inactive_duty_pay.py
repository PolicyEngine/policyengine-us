from policyengine_us.model_api import *


class wi_military_reserve_inactive_duty_pay(Variable):
    value_type = float
    entity = Person
    label = "National Guard and reserve pay for service other than active duty"
    unit = USD
    documentation = (
        "The part of military_service_income that is National Guard or "
        "reserve pay for service other than active duty: basic pay under 37 "
        "USC 204(a)(2) and inactive-duty training compensation under 37 USC "
        "206 or 206a. The rest of military_service_income is treated as "
        "active-duty pay."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/57m",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=8",
    )
