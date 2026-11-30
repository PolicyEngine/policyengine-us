from policyengine_us.model_api import *


class tax_unit_social_security_for_taxability(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax unit Social Security for taxability"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5",
        "https://www.irs.gov/faqs/social-security-income",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        total_name = "tax_unit_social_security"
        # Read the total so Core invalidates cached results if a branch
        # later supplies an override.
        total_social_security = tax_unit(total_name, period)
        total_holder = tax_unit.get_holder(total_name)
        is_dependent = person("is_tax_unit_dependent", period)
        social_security = person("social_security", period)
        if period in total_holder.get_input_periods(tax_unit.simulation.branch_name):
            filer_social_security = total_social_security - tax_unit.sum(
                is_dependent * social_security
            )
        else:
            filer_social_security = tax_unit.sum(~is_dependent * social_security)
        return max_(0, filer_social_security)
