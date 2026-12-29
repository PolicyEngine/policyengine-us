from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_identified_nonparent,
    dc_tanf_parent_entries,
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
        # Only unresolved relationships need the fallback. A complete
        # pair of links can rule a filer out even if a count includes a
        # stepchild. For other families retain the existing caretaker test.
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        related_child = child & ~person("dc_gac_eligible_child", period)
        _, parent, _, _ = dc_tanf_parent_entries(person, period, related_child)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        claims = head_or_spouse & person.tax_unit.any(related_child)
        # Who claims only an unrelated child says nothing about a related one at home.
        claims_other = head_or_spouse & person.tax_unit.any(child)
        caretaker = claims | (claims_other & ~home.any(related_child))
        return (
            ~child
            & ~parent
            & ~caretaker
            & ~dc_tanf_identified_nonparent(person, period)
        )
