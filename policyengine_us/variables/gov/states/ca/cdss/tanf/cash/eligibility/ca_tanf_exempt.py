from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility._parents import (
    calworks_parents,
)


class ca_tanf_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Exempt Eligibility"
    documentation = (
        "An exempt unit gets a higher maximum aid payment. Each parent, aided "
        "stepparent and caretaker relative in the home has to get SSI, in-home "
        "supportive services, state disability insurance or temporary workers' "
        "compensation (MPP 89-110.21). A child's or a grandparent's SSI isn't enough. "
        "If no entry says which adult of the child's tax unit is the parent, one who "
        "gets such a benefit may be, and the unit is exempt."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=36",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=40",
    )

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ca.cdss.tanf.cash.exempt
        # SSI spreads a railroad lump sum over the year, so test receipt without it,
        # as ca_tanf_is_assistance_unit_member does.
        without_awards = without_railroad_lump_sums(spm_unit.members, period)
        gets_benefit = add(without_awards, period, sources) > 0
        _, parent, may_be_parent = calworks_parents(spm_unit, period, parameters)
        each_parent = ~spm_unit.any(parent & ~gets_benefit)
        another_may_be_parent = spm_unit.any(may_be_parent & ~parent & gets_benefit)
        return spm_unit.any(gets_benefit) & (each_parent | another_may_be_parent)
