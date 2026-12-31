from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_entries,
    dc_tanf_unrelated_child,
)


class dc_tanf_is_possible_relative(Variable):
    value_type = bool
    entity = Person
    label = "Adult who may be a relative, not a parent, of the children at home for DC Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(d)",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        # A parent is in the TANF unit. Another adult isn't, except for a caretaker
        # relative who asks for it. The model counts all of them. An adult who claims
        # a child looks like a parent. Of the others, only own_children_in_household
        # or a parent id shows a parent.
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        related_child = child & ~dc_tanf_unrelated_child(person, period)
        _, parent, _, _ = dc_tanf_parent_entries(person, period, related_child)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        claims = head_or_spouse & person.tax_unit.any(related_child)
        # Who claims only an unrelated child says nothing about a related one at home.
        claims_other = head_or_spouse & person.tax_unit.any(child)
        caretaker = claims | (claims_other & ~home.any(related_child))
        return ~child & ~parent & ~caretaker
