from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    nonparent_relatives,
    parent_roles,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_is_assistance_unit_member import (
    relatives_left_out,
)


class ca_tanf_one_aided_relative(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The only adult in the CalWORKs unit is a relative who raises the children"
    documentation = (
        "MPP 82-828.21 lets one nonparent relative join the children's unit on "
        "request. The unit's size is then right, so it gets each increase of the "
        "maximum payment, and all of the relative's income counts."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=19",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child = parent_roles(person, period, parameters)[0]
        adult = ~child & person("ca_tanf_is_assistance_unit_member", period)
        relative = nonparent_relatives(person, period, child)
        # Once somebody anywhere enters a membership, Core stores everybody else as a
        # member. Don't charge a relative whom the unit would leave out.
        relative &= ~relatives_left_out(person, period, parameters, child)
        return (spm_unit.sum(adult) == 1) & spm_unit.any(adult & relative)
