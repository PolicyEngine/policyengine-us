from policyengine_us.model_api import *


class co_sales_tax_refund_qualifying_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado sales tax refund modified AGI of the only qualified joint filer"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = (
        "Report the qualified person's modified AGI on a joint return with "
        "one qualified filer when joint return totals cannot establish the "
        "person's share. The estimate uses the qualified person's federal "
        "AGI and exempt Social Security. It apportions reported Colorado-taxable "
        "bond interest by each filer's federally exempt interest, using the "
        "full reported bond amount when neither filer reports federally exempt interest."
    )
    reference = "https://leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=760"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        eligible = person("co_sales_tax_refund_person_eligible", period)
        agi = person("adjusted_gross_income_person", period)
        exempt_ss = max_(
            0,
            person("social_security", period)
            - person("taxable_social_security", period),
        )
        qualified_agi = tax_unit.sum(eligible * (agi + exempt_ss))
        p = parameters(period).gov.states.co.tax.income.credits.sales_tax_refund
        if "co_taxable_state_local_bond_interest" not in p.magi_sources:
            return qualified_agi
        interest = max_(0, person("tax_exempt_interest_income", period))
        filer_interest = tax_unit.sum(
            interest * person("is_tax_unit_head_or_spouse", period)
        )
        # On a two-person joint return both members are filers. The general
        # role inference can miss a minor spouse unless their role is supplied.
        filer_interest = where(
            tax_unit.nb_persons() == 2, tax_unit.sum(interest), filer_interest
        )
        qualified_interest = tax_unit.sum(interest * eligible)
        share = np.divide(
            qualified_interest,
            filer_interest,
            out=np.ones_like(filer_interest),
            where=filer_interest > 0,
        )
        return (
            qualified_agi
            + tax_unit("co_taxable_state_local_bond_interest", period) * share
        )
