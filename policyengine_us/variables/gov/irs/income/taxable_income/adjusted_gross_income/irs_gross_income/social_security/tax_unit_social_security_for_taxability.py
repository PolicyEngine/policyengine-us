from policyengine_us.model_api import *
from policyengine_us.tools.general import (
    has_input_for_period,
    reform_changed_variable,
)


class tax_unit_social_security_for_taxability(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax unit Social Security for taxability"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5",
        "https://www.irs.gov/faqs/social-security-income",
    )

    def formula(tax_unit, period, parameters):
        simulation = tax_unit.simulation
        total_name = "tax_unit_social_security"
        # Read the total first, so that a total entered later clears this amount.
        total = tax_unit(total_name, period)
        person = tax_unit.members
        is_dependent = person("is_tax_unit_dependent", period)
        social_security = person("social_security", period)
        if has_input_for_period(simulation, total_name, period) or (
            reform_changed_variable(simulation.tax_benefit_system, total_name, period)
        ):
            return max_(0, total - tax_unit.sum(is_dependent * social_security))
        # Sum the filers' benefits directly. Taking a large dependent benefit out
        # of the float32 total would round away the filers' cents.
        # Benefits count for the person who receives them (26 USC 86(d)(1)),
        # so an unrelated resident who is neither a filer nor a dependent stays out.
        on_return = on_federal_return(person, period)
        return max_(0, tax_unit.sum(on_return * social_security))
