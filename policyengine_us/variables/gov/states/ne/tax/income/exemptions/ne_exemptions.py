from policyengine_us.model_api import *


def ne_personal_exemption_filer_count(tax_unit, period):
    person = tax_unit.members
    filers = person("is_tax_unit_head", period) | (
        person("is_tax_unit_spouse", period)
        & person.tax_unit("tax_unit_is_joint", period)
    )
    credit_eligible_elsewhere = person(
        "ne_claimable_for_federal_child_or_dependent_credit", period
    )
    return tax_unit("head_spouse_count", period) - tax_unit.sum(
        filers & credit_eligible_elsewhere
    )


class ne_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Nebraska exemptions amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716.01",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2025/f_Individual_Income_Tax_Booklet.pdf#page=12",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ne.tax.income.exemptions
        filer_count = ne_personal_exemption_filer_count(tax_unit, period)
        # Schedule 8812 lists eligible dependents and reports a combined
        # credit. Use those counts only if the return takes a federal credit.
        eligible_dependents = tax_unit.sum(
            tax_unit.members("ctc_individual_maximum", period) > 0
        )
        dependents_with_credits = eligible_dependents * (
            tax_unit("ctc_value", period) > 0
        )
        return (filer_count + dependents_with_credits) * p.amount
