from policyengine_us.model_api import *


class filer_tax_exempt_social_security(Variable):
    value_type = float
    entity = TaxUnit
    label = "Filer's tax-exempt Social Security"
    unit = USD
    documentation = (
        "Social Security benefits of the head and spouse that section 86 "
        "leaves out of this return's AGI. A reported tax_exempt_social_security "
        "total is accepted as a household amount, with known dependent benefits "
        "removed. Supply filer_tax_exempt_social_security directly to report "
        "only the filers' amount."
    )
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5"

    def formula(tax_unit, period, parameters):
        legacy_name = "tax_exempt_social_security"
        # Read the total so a later input invalidates cached filer amounts.
        legacy_total = tax_unit(legacy_name, period)
        holder = tax_unit.get_holder(legacy_name)
        if period in holder.get_input_periods(tax_unit.simulation.branch_name):
            person = tax_unit.members
            dependents = person("is_tax_unit_dependent", period)
            dependent_benefits = tax_unit.sum(
                dependents * person("social_security", period)
            )
            return max_(0, legacy_total - dependent_benefits)
        return tax_unit("tax_unit_social_security_for_taxability", period) - tax_unit(
            "tax_unit_taxable_social_security", period
        )
