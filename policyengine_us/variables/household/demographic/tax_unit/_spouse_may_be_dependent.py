from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def spouse_may_be_dependent(tax_unit, period):
    """Whether a spouse may read as an adult dependent of this return.

    Once somebody in the run enters is_tax_unit_spouse, Core stores false for
    everybody without an entry of their own (policyengine-core#810).
    """
    name = "is_tax_unit_spouse"
    if not has_input_for_period(tax_unit.simulation, name, period):
        return tax_unit.filled_array(False)
    person = tax_unit.members
    adult_dependent = person("is_tax_unit_dependent", period) & ~person(
        "is_child", period
    )
    return (
        (tax_unit.nb_persons() > 1)
        & tax_unit.any(adult_dependent & ~reported(person, name, period))
        & ~tax_unit.any(person(name, period))
    )
