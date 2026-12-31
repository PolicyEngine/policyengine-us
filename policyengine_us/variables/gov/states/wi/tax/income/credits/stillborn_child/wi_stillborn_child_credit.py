from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    applied_state_non_refundable_credit,
)


class wi_stillborn_child_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin stillborn child credit on the standard tax path"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    documentation = (
        "Credit applied to the liability remaining after earlier credits on the "
        "standard Wisconsin tax path. A filer who claims the retirement income "
        "exclusion may claim no credit listed under Wis. Stat. 71.07, including "
        "this one; final Wisconsin income tax retains the separate path "
        "selection."
    )
    reference = (
        # Wis. Stat. 71.07(8n) and 71.10(4)(ct). PDF pages 50, 58
        "https://docs.legis.wisconsin.gov/statutes/statutes/71.pdf#page=50",
        "https://www.revenue.wi.gov/TaxForms2026/2026-Form1-Inst.pdf#page=17",
    )

    def formula(tax_unit, period, parameters):
        ordered_credits = parameters(
            period
        ).gov.states.wi.tax.income.credits.non_refundable
        return applied_state_non_refundable_credit(
            tax_unit,
            period,
            ordered_credits,
            "wi_income_tax_before_credits",
            "wi_stillborn_child_credit",
            "wi_stillborn_child_credit_potential",
        )
