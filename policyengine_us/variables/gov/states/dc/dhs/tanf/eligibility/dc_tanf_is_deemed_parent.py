from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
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
        year = period.this_year
        paid_child = _paid_child(person, period)
        # Without reported parents, a grandparent on SSI claiming a grandchild
        # stands in as the parent unless parent_1_id or parent_2_id names someone else.
        stand_in = (
            person("is_tax_unit_head_or_spouse", year)
            & person.tax_unit.any(paid_child & ~has_parent_ids(person, year))
            & ~person.spm_unit.any(person("is_parent", year))
        )
        return person("dc_tanf_receives_ssi", period) & (
            is_parent_of_any(person, year, paid_child) | stand_in
        )


def _paid_child(person, period):
    return (
        person("dc_pap_eligible_child", period)
        & ~person("dc_tanf_receives_ssi", period)
        & ~person("dc_gac_eligible_child", period)
    )


def parent_of_paid_child(person, period, excluded=None):
    paid_child = _paid_child(person, period)
    if excluded is not None:
        paid_child &= ~excluded
    return is_parent_of_any(person, period.this_year, paid_child)
