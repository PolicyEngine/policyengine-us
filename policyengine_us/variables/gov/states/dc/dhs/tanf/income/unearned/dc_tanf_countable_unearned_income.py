from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_evidence,
    dc_tanf_receives_ssi,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_countable_income import (
    annual_cents,
    monthly_sources,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class dc_tanf_countable_unearned_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = (
        "DC Temporary Assistance for Needy Families (TANF) countable unearned income"
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(a)(8)",
        # § 4-205.11(b) controls over the manual's no-deeming instruction.
        # The parent's other income enters dc_tanf_countable_income separately.
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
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
        unearned_income = monthly_sources(person, period, p.sources.unearned)
        child_support = annual_cents(person, period, "child_support_received") / 1200

        # Support received by either parent belongs to the children. When
        # only some children receive SSI, membership already preserves the
        # full unit if an unallocated payment exceeds the disregard. An adult
        # who is outside the unit without SSI is no parent of the children.
        child = person("dc_pap_eligible_child", period) & ~gac_child
        count_support = ~spm_unit.any(child) | spm_unit.any(child & member)
        year = period.this_year
        # Keep local links and counts when another family enters is_parent.
        possible = (
            person("is_tax_unit_head_or_spouse", period)
            | person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        identified, nonparent = dc_tanf_parent_evidence(person, period)
        parent = (
            ~excluded
            & ~gac_child
            & ~child
            & (member | dc_tanf_receives_ssi(person, period))
            & (identified | (possible & ~nonparent))
        )
        parent_support = spm_unit.sum(child_support * parent) * count_support
        own_support = child_support * (parent & member)

        # dc_tanf_countable_income removes a GAC child's gross unearned income,
        # child support included, so it is in this total, and only the TANF
        # unit's child support is disregarded here.
        total_unearned_income = (
            spm_unit.sum(unearned_income * (member | gac_child) - own_support)
            + parent_support
        )
        unit_support = (
            spm_unit.sum(child_support * member - own_support) + parent_support
        )
        child_support_deduction = min_(unit_support, p.deductions.child_support)

        return max_(0, total_unearned_income - child_support_deduction)
