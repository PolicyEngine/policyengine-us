from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)


class ca_tanf_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Exempt Eligibility"
    definition_period = YEAR
    defined_for = StateCode.CA
    # PDF pages 36-37, 40-41
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=36",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=40",
    )

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ca.cdss.tanf.cash.exempt
        # SSI spreads a railroad lump sum over the year, so test receipt without it,
        # as ca_tanf_is_assistance_unit_member does.
        without_awards = without_railroad_lump_sums(spm_unit, period)
        qualifies = add(without_awards.members, period, sources) > 0
        # MPP 89-110.21-.22, Examples 1 and 5. Each parent must qualify.
        person = spm_unit.members
        parent = person("ca_tanf_parent_or_spouse", period)
        child, _, _, _ = parent_roles(person, period, parameters)
        has_child = person.spm_unit.any(child)
        # Without a parent, an adult is in the unit as a caretaker relative (MPP
        # 82-828.21) and must qualify too. An unaided one needs no benefit (89-110.23).
        caretaker = has_child & ~child & ~person.spm_unit.any(parent)
        is_member = person("ca_tanf_is_assistance_unit_member", period)
        qualifies = qualifies | (caretaker & ~is_member)
        # MPP 89-110.213 tests only the pregnant person without a child.
        responsible = where(
            has_child, parent | caretaker, person("is_pregnant", period)
        )
        # Keep the unit test for receipt if nobody can be identified.
        return where(
            spm_unit.any(responsible),
            ~spm_unit.any(responsible & ~qualifies),
            add(without_awards, period, sources) > 0,
        )
