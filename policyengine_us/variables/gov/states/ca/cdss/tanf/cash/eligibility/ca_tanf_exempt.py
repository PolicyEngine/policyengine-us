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
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=36"

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ca.cdss.tanf.cash.exempt
        # SSI spreads a railroad lump sum over the year, so test receipt without it,
        # as ca_tanf_is_assistance_unit_member does.
        without_awards = without_railroad_lump_sums(spm_unit, period)
        qualifies = add(without_awards.members, period, sources) > 0
        # MPP 89-110.21-.22, Examples 1 and 5. Each parent must qualify.
        # Keep the unit test for receipt if no parent or caretaker is identified.
        person = spm_unit.members
        caretaker = person("ca_tanf_nonparent_caretaker", period)
        parent = person("ca_tanf_parent_or_spouse", period) | caretaker
        # MPP 89-110.23, Example 4. An unaided nonparent caretaker qualifies.
        unaided = person("ca_tanf_unaided_nonparent_caretaker", period)
        qualifies = qualifies | unaided
        # MPP 89-110.213 tests only the pregnant person without a child.
        pregnant = person("is_pregnant", period)
        if pregnant.any():
            child, _, _, _ = parent_roles(person, period, parameters)
            parent = where(person.spm_unit.any(child), parent, pregnant)
        return where(
            spm_unit.any(parent),
            ~spm_unit.any(parent & ~qualifies),
            add(without_awards, period, sources) > 0,
        )
