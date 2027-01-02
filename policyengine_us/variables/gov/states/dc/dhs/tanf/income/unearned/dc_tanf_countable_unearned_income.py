from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.dc_pap_eligible_child import (
    within_child_age_limit,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_entries,
    dc_tanf_parent_spouse,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class dc_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "DC Temporary Assistance for Needy Families (TANF) countable unearned income"
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(a)(8)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(b)(1)",
        # An SSI recipient's income is never deemed to the assistance unit.
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf.income
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        excluded = person("dc_tanf_excluded_student_age_dependent", period)
        member = member & ~excluded
        gac_child = person("dc_gac_eligible_child", period)
        unearned_income = person("dc_tanf_gross_unearned_income", period)
        child_support = add(person, period, ["child_support_received"])

        # Support received by either parent belongs to the children. When
        # only some children receive SSI, membership already preserves the
        # full unit if an unallocated payment exceeds the disregard. An adult
        # who is outside the unit without SSI is no parent of the children.
        child = person("dc_pap_eligible_child", period) & ~gac_child
        count_support = ~spm_unit.any(child) | spm_unit.any(child & member)
        parent = (
            ~excluded
            & ~gac_child
            & ~child
            & (member | dc_tanf_receives_ssi(person, period))
            & (
                person("is_tax_unit_head_or_spouse", period)
                | person("is_parent", period)
            )
        )
        parent_support = spm_unit.sum(child_support * parent) * count_support
        own_support = child_support * (parent & member)

        # Membership excludes GAC children from both income and support.
        total_unearned_income = (
            spm_unit.sum(unearned_income * member - own_support) + parent_support
        )
        unit_support = (
            spm_unit.sum(child_support * member - own_support) + parent_support
        )
        child_support_deduction = min_(unit_support, p.deductions.child_support)

        # Another adult's contribution counts (4-205.22(b)(1)). The model can keep
        # adults in the unit whom neither a count nor the id of a claimed child shows
        # as parents. Their own income counts already, and the contribution only as
        # far as it is more.
        given = person("dc_tanf_household_member_contribution", period) * member
        if given.any():
            children = person("dc_pap_eligible_child", period)
            related = children & ~dc_tanf_unrelated_child(person, period)
            _, shown, _, _ = dc_tanf_parent_entries(person, period, related)
            year = period.this_year
            # A count can mean a grown daughter even when she is less than
            # 15 years younger. If every child names both parents, use those
            # links before deciding whose wages could cover the contribution.
            open_slot = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            shown &= person.spm_unit.any(related & open_slot) | (
                linked_child_count(person, year, related) > 0
            )
            young = within_child_age_limit(person, period, parameters)
            # A minor filing separately can also identify a parent in the unit.
            shown |= linked_child_count(person, year, young & member) > 0
            spouse = dc_tanf_parent_spouse(person, year, shown & member)
            other = member & ~children & ~young & ~shown & ~spouse & (given <= 0)
            pay = person("dc_tanf_earned_income_after_disregard_person", period)
            # Only support still counted under 4-205.11(a)(8) can cover a gift.
            disregarded = min_(
                spm_unit.sum(child_support * other), child_support_deduction
            )
            # A loss cannot offset a contribution or create one in another home.
            counted = max_(
                spm_unit.sum((pay + unearned_income) * other) - disregarded, 0
            )
            total_unearned_income = total_unearned_income - min_(
                spm_unit.sum(given), counted
            )

        return max_(0, total_unearned_income - child_support_deduction)
