from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.filer_tax_exempt_social_security import (
    calculate_filer_tax_exempt_social_security,
    filers_part_of_total,
)


class filer_social_security_excluded_from_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Filers' Social Security excluded from AGI"
    unit = USD
    hidden_input = True
    documentation = (
        "The filers' untaxed Social Security for income measures that add it "
        "to AGI. Calculated for every return: from its own entry of "
        "filer_tax_exempt_social_security if there is one, and otherwise as "
        "that variable's formula does. Enter that variable, not this one."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5",
    )

    def formula(tax_unit, period, parameters):
        # The model can't work out taxable benefits before 2015. Only entries
        # count there.
        simulation = tax_unit.simulation
        name = "filer_tax_exempt_social_security"
        amount = tax_unit(name, period)
        if has_input_for_period(simulation, name, period) and has_input_for_period(
            simulation, "tax_exempt_social_security", period
        ):
            entered = np.rint(amount.astype(float) * 100) != 0
            return where(entered, amount, filers_part_of_total(tax_unit, period, 0))
        return amount

    def formula_2015(tax_unit, period, parameters):
        name = "filer_tax_exempt_social_security"
        amount = tax_unit(name, period)
        if not has_input_for_period(tax_unit.simulation, name, period):
            return amount
        # One return's entry skips the formula for all returns and leaves 0 in
        # the others (PolicyEngine/policyengine-core#810).
        entered = np.rint(amount.astype(float) * 100) != 0
        return where(
            entered,
            amount,
            calculate_filer_tax_exempt_social_security(tax_unit, period),
        )
