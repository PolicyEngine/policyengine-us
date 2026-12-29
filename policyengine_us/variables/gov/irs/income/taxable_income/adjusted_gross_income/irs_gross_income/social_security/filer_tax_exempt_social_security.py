from policyengine_us.model_api import *


def filers_part_of_total(tax_unit, period, otherwise):
    """An entered tax_exempt_social_security total less the dependents' benefits.

    Returns whose total is zero take `otherwise`. Core fills in 0 for every
    return that doesn't enter the total (PolicyEngine/policyengine-core#810).
    A zero beside benefits can't be an answer either: section 86 taxes at most
    85 percent of them.
    """
    total = tax_unit("tax_exempt_social_security", period)
    person = tax_unit.members
    dependent = person("is_tax_unit_dependent", period)
    benefits = tax_unit.sum(dependent * person("social_security", period))
    # A total below the dependents' benefits can't include them, so all of it
    # is the filers' own. Compare whole cents.
    cents = np.rint(total.astype(float) * 100)
    includes_dependents = cents >= np.rint(benefits.astype(float) * 100)
    filers_part = where(includes_dependents, total - benefits, total)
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
        "benefits. If the total is below those benefits, all of it is the "
        "filers' own. A total of zero counts as not entered. Enter "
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
