from policyengine_us.model_api import *


def filers_part_of_total(tax_unit, period, otherwise):
    """An entered tax_exempt_social_security total less the dependents' benefits.

    Returns whose total is zero take `otherwise`. Core fills in 0 for every
    return that doesn't enter the total (PolicyEngine/policyengine-core#810).
    Only a negative net benefit establishes a net repayment. A zero sum
    can also mean the filers didn't enter their individual benefits.
    """
    total = tax_unit("tax_exempt_social_security", period)
    person = tax_unit.members
    dependent = person("is_tax_unit_dependent", period)
    social_security = person("social_security", period)
    benefits = tax_unit.sum(dependent * social_security)
    # Round each person's annual amount before combining the spouses so
    # floating-point residue can't turn an offset into a repayment.
    person_cents = np.rint(social_security.astype(float) * 100)
    filer_cents = tax_unit.sum(~dependent * person_cents)
    # Absent a net repayment, keep a smaller positive total for the filers.
    cents = np.rint(total.astype(float) * 100)
    includes_dependents = cents >= np.rint(benefits.astype(float) * 100)
    filers_part = where(includes_dependents, total - benefits, total)
    filers_part = where(filer_cents < 0, 0, max_(0, filers_part))
    return where(cents != 0, filers_part, otherwise)


def calculate_filer_tax_exempt_social_security(tax_unit, period):
    """The filers' amount for a return that doesn't enter it directly."""
    total_name = "tax_exempt_social_security"
    # Read the total first, so that a total entered later clears this amount.
    tax_unit(total_name, period)
    amount = tax_unit("tax_unit_social_security_for_taxability", period) - tax_unit(
        "tax_unit_taxable_social_security", period
    )
    if has_input_for_period(tax_unit.simulation, total_name, period):
        return filers_part_of_total(tax_unit, period, amount)
    return amount


class filer_tax_exempt_social_security(Variable):
    value_type = float
    entity = TaxUnit
    label = "Filer's tax-exempt Social Security"
    unit = USD
    documentation = (
        "Social Security benefits of the head and spouse that section 86 "
        "leaves out of this return's AGI. An entered tax_exempt_social_security "
        "total counts as the whole tax unit's amount, less the dependents' "
        "benefits. The filers' share cannot be negative and is zero if "
        "their combined benefits are negative after repayments. Otherwise "
        "a smaller positive total belongs to the filers. A zero or missing "
        "total uses calculated benefits from 2015 onward. Before 2015 only "
        "entries count. Enter "
        "filer_tax_exempt_social_security to report the filers' amount "
        "directly."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5",
    )

    def formula(tax_unit, period, parameters):
        # The model can't work out taxable benefits before 2015, when its
        # federal income parameters start. Only an entered total counts there.
        return filers_part_of_total(tax_unit, period, 0)

    def formula_2015(tax_unit, period, parameters):
        return calculate_filer_tax_exempt_social_security(tax_unit, period)
