from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ssi_co_resident_spouse_index(Variable):
    value_type = int
    entity = Person
    label = "Row of the spouse SSI recognizes in the household"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "The position, in this simulation's list of people, of the co-resident "
        "spouse whose income and resources SSI considers, or -1 without one. "
        "Formulas share this lookup, so a simulation works it out once a year. "
        "Positions change with the people in the simulation, so it can't be an "
        "input: supply marital units and tax roles."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1202",
        "https://www.ecfr.gov/current/title-20/section-416.1806",
    )

    def formula(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        return _ssi_established_spouse_indices(person, period, first, second)
