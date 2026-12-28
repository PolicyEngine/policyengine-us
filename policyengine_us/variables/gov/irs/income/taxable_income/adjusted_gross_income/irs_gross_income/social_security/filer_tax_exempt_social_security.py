from policyengine_us.model_api import *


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
        "filers' own. Enter filer_tax_exempt_social_security to report the "
        "filers' amount directly."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5",
    )

    def formula(tax_unit, period, parameters):
        total_name = "tax_exempt_social_security"
        # Read the total first, so that a total entered later clears this amount.
        total = tax_unit(total_name, period)
        amount = tax_unit("tax_unit_social_security_for_taxability", period) - tax_unit(
            "tax_unit_taxable_social_security", period
        )
        if not has_input_for_period(tax_unit.simulation, total_name, period):
            return amount
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        benefits = tax_unit.sum(dependent * person("social_security", period))
        # A total below the dependents' benefits can't include them, so all of it
        # is the filers' own. Compare whole cents.
        cents = np.rint(total.astype(float) * 100)
        includes_dependents = cents >= np.rint(benefits.astype(float) * 100)
        entered = where(includes_dependents, total - benefits, total)
        # An input fills other tax units' rows with zeros. Only a single tax unit
        # can report an unambiguous zero.
        return where((tax_unit.count == 1) | (cents != 0), entered, amount)
