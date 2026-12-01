from policyengine_us.model_api import *


class id_retirement_benefits_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho retirement benefits deduction"
    unit = USD
    reference = [
        "https://legislature.idaho.gov/statutesrules/idstat/title63/t63ch30/sect63-3022a/",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=45",
    ]
    definition_period = YEAR
    defined_for = StateCode.ID

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.id.tax.income.deductions.retirement_benefits
        filing_status = tax_unit("filing_status", period)
        # Line 8a
        # Max retirement benefits deduction amount
        cap = p.cap[filing_status]
        # Lines 8b and 8c: retirement benefits received by the head or spouse.
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        railroad = person("railroad_benefits", period)
        repayments = person("railroad_benefit_repayments", period)
        net_railroad = max_(railroad - max_(repayments, 0), 0)
        ss_retirement = max_(person("social_security_retirement", period), 0)
        offsets = tax_unit.sum((net_railroad + ss_retirement) * head_or_spouse)
        # Line 8d: the cap after retirement benefit offsets.
        ded_amt = max_(cap - offsets, 0)
        # Line 8e
        # Qualified retirement benefits included in federal income
        # The head or spouse condition is included in the eligible person variable
        relevant_income = add(
            tax_unit,
            period,
            ["id_retirement_benefits_deduction_relevant_income"],
        )
        # Line 8f
        return min_(ded_amt, max_(relevant_income, 0))
