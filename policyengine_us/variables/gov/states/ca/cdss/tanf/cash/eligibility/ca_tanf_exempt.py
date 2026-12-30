from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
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
        person = spm_unit.members
        parent = person("ca_tanf_parent_or_spouse", period)
        child, _, _, _ = parent_roles(person, period, parameters)
        has_child = person.spm_unit.any(child)
        # Without parents, test each caretaker, including unaided relatives
        # (MPP 89-110.23). Use the child's return only absent a marked adult.
        marked = ~child & person("is_grandparent_raising_grandchild", period)
        fallback = has_child & ~person.spm_unit.any(parent | marked)
        caretaker = marked & has_child & ~person.spm_unit.any(parent)
        if fallback.any():
            unit = spm_unit.members_entity_id
            filer = fallback & ~child & person("is_tax_unit_head_or_spouse", period)
            for member in group_member_indices(person.tax_unit):
                claims_child = (member >= 0) & child[member] & (unit[member] == unit)
                caretaker = caretaker | (filer & claims_child)
        responsible = parent | caretaker
        # MPP 89-110.213 tests only the pregnant person without a child.
        pregnant = person("is_pregnant", period)
        if pregnant.any():
            responsible = where(has_child, responsible, pregnant)
        return where(
            spm_unit.any(responsible),
            ~spm_unit.any(responsible & ~qualifies),
            add(without_awards, period, sources) > 0,
        )
