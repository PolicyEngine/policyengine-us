from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class dc_tanf_is_deemed_parent(Variable):
    value_type = bool
    entity = Person
    label = "SSI parent of a paid DC TANF child"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(d)(1)",
    )

    def formula(person, period, parameters):
        return person("dc_tanf_receives_ssi", period) & parent_of_paid_child(
            person, period
        )


def parent_of_paid_child(person, period, excluded=None):
    paid_child = (
        person("dc_pap_eligible_child", period)
        & ~person("dc_tanf_receives_ssi", period)
        & ~person("dc_gac_eligible_child", period)
    )
    if excluded is not None:
        paid_child &= ~excluded
    return is_parent_of_any(person, period.this_year, paid_child)
