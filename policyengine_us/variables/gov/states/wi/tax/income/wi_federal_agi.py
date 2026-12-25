from policyengine_us.model_api import *


class wi_federal_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin federal adjusted gross income for Wisconsin purposes"
    unit = USD
    documentation = (
        "Form 1 line 3: federal adjusted gross income (line 1) plus the "
        "Schedule I adjustments (line 2). Schedule SB and Schedule 2440W "
        "income tests use this amount."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = "https://www.revenue.wi.gov/TaxForms2026/2026-Form1.pdf#page=1"
    adds = ["adjusted_gross_income", "wi_schedule_i_adjustment"]
