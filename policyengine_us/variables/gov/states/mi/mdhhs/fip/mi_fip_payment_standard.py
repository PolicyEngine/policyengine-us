from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.fip._family import (
    partner_index,
)


class mi_fip_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan FIP payment standard"
    unit = USD
    documentation = (
        "The lower ineligible-grantee amounts apply when no one in the group "
        "can be the eligible grantee. A parent who is still a dependent child "
        "by age can be the grantee, but the model knows them as a parent only "
        "from own_children_in_household or their child's parent_1_id or "
        "parent_2_id."
    )
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/RF/Public/RFT/210.pdf",
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_2023.pdf",
        # PDF pages 2-3
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/515.pdf#page=2",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.payment_standard
        size = spm_unit("spm_unit_size", period)
        return _payment_standard(size, p, p.base)

    def formula_2017(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip.payment_standard
        size = spm_unit("mi_fip_certified_group_size", period)
        person = spm_unit.members
        year = period.this_year
        # An SSI recipient can't be the eligible grantee. BEM 515 gives a
        # grantee disqualified for immigration status the eligible-grantee
        # rate, though they are outside the certified group.
        can_be_grantee = person("mi_fip_is_in_financial_group", period)
        adult = ~person("mi_fip_meets_dependent_child_age_limit", year)
        # A parent who is a dependent child by age is the grantee only in a
        # unit without an adult other than their spouse or their child's other
        # parent.
        unit = person.spm_unit.members_entity_id
        partner = partner_index(person, period)
        adult_partner = (partner >= 0) & (unit[partner] == unit) & adult[partner]
        other_adults = spm_unit.project(spm_unit.sum(adult)) - adult_partner
        student_parent = person("is_parent", year) & (other_adults == 0)
        has_eligible_grantee = spm_unit.any(can_be_grantee & (adult | student_parent))
        standard = where(
            has_eligible_grantee,
            _payment_standard(size, p, p.base),
            _payment_standard(size, p, p.ineligible_grantee),
        )
        return where(size > 0, standard, 0)


def _payment_standard(size, p, schedule):
    # For size 8 and up, use the size 7 amount plus an amount for each
    # additional person.
    capped_size = min_(size, p.max_household_size)
    additional_persons = max_(size - p.max_household_size, 0)
    return schedule.calc(capped_size) + additional_persons * p.additional
