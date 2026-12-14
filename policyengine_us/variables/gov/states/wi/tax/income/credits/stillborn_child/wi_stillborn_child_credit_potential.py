from policyengine_us.model_api import *


class wi_stillborn_child_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin stillborn child credit before liability limit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    documentation = (
        "Stillborn child credit on Form 1 line 15 before applying the ordered "
        "nonrefundable credit limit. The model assumes full-year residents "
        "filing Form 1; part-year residents and nonresidents cannot claim the "
        "credit under Wis. Stat. 71.07(8n)(c)1, and the model has no residency "
        "input."
    )
    reference = (
        # Wis. Stat. 71.07(8n).
        "https://docs.legis.wisconsin.gov/statutes/statutes/71.pdf#page=50",
        "https://www.revenue.wi.gov/TaxForms2026/2026-Form1-Inst.pdf#page=17",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.credits.stillborn_child
        filing_status = tax_unit("filing_status", period)
        stillbirths = tax_unit("tax_unit_stillborn_children", period)
        # Wis. Stat. 71.07(8n)(c)4-6: an amount for each stillbirth, by
        # filing status, each for the taxable year in which the stillbirth
        # occurs (71.07(8n)(b)). The statute sets no other annual limit.
        return stillbirths * p.amount[filing_status]
