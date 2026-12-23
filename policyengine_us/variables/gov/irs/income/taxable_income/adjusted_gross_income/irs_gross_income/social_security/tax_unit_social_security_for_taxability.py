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
        total_variable = total_holder.variable
        standard_sum = (
            total_variable.get_formula(period) is None
            and total_variable.adds == ["social_security"]
            and not total_variable.subtracts
            and total_variable.defined_for is None
            and total_variable.end is None
            and total_variable.uprating is None
        )
        reported = period in total_holder.get_input_periods(
            tax_unit.simulation.branch_name
        )
        # The direct sum avoids losing filer cents in a large dependent total.
        if standard_sum and not reported:
            return max_(0, tax_unit.sum(~is_dependent * social_security))
        return max_(
            0, total_social_security - tax_unit.sum(is_dependent * social_security)
        )
