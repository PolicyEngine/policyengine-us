from policyengine_us.model_api import *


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
        # An SSI recipient's income is never deemed to the assistance unit.
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf.income
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        gac_child = person("dc_gac_eligible_child", period)
        unearned_income = person("dc_tanf_gross_unearned_income", period)
        child_support = add(person, period, ["child_support_received"])

        # A parent on SSI isn't a member, and the parent's own income doesn't
        # count. Child support that the parent receives is for the children, so
        # it still counts. If some of the children get SSI too, the entry
        # doesn't say whose support it is, so give each child an equal share.
        child = person("dc_pap_eligible_child", period) & ~gac_child
        children = spm_unit.sum(child)
        member_children = spm_unit.sum(child & member)
        member_share = where(children > 0, member_children / max_(children, 1), 1)
        parent = person("is_tax_unit_head_or_spouse", period) | person(
            "is_parent", period
        )
        outside_parent = parent & ~member & ~gac_child
        parent_support = spm_unit.sum(child_support * outside_parent) * member_share

        # dc_tanf_countable_income removes a GAC child's gross unearned income,
        # child support included, so it is in this total, and only the TANF
        # unit's child support is disregarded here.
        total_unearned_income = (
            spm_unit.sum(unearned_income * (member | gac_child)) + parent_support
        )
        unit_support = spm_unit.sum(child_support * member) + parent_support
        child_support_deduction = min_(unit_support, p.deductions.child_support)

        return max_(0, total_unearned_income - child_support_deduction)
