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
        "nonrefundable credit limit. tax_unit_stillborn_children counts only "
        "stillbirths that meet Wis. Stat. 71.07(8n): a birth in Wisconsin "
        "resulting in a stillbirth for which a fetal death report is required "
        "under s. 69.18(1)(e)1 ((a)2), claimed by a parent who submits a copy "
        "of that report with the return ((c)7). The model assumes full-year "
        "residents filing Form 1 for a 12-month taxable year: part-year "
        "residents and nonresidents cannot claim the credit ((c)1), nor can a "
        "return for a shorter taxable year unless the taxpayer died ((c)2). "
        "The model has no residency input."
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
        # Wis. Stat. 71.07(8n)(b): 2,000 for the taxable year in which the
        # stillbirth occurs. (c)4-6 set maximums for each stillbirth by
        # filing status, which limit that amount but do not raise it.
        per_stillbirth = stillbirths * p.amount[filing_status]
        return min_(per_stillbirth, p.max)
