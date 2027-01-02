from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)


class dc_tanf_unit_is_open(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Entries leave open who is in the DC TANF assistance unit"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Whether the model counts somebody in the family's TANF unit who may not "
        "belong to it by law: a person on SSI, or an adult who may be a relative "
        "and not a parent of the children."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(d)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        related_child = person(
            "dc_pap_eligible_child", period
        ) & ~dc_tanf_unrelated_child(person, period)
        relatives = spm_unit.sum(
            member & person("dc_tanf_is_possible_relative", period)
        )
        # Without a related child at home a pregnant woman makes the unit, and she
        # is a possible relative herself. So it takes a second one there.
        enough = where(spm_unit.any(related_child), 1, 2)
        member_on_ssi = spm_unit.any(member & dc_tanf_receives_ssi(person, period))
        return member_on_ssi | (relatives >= enough)
