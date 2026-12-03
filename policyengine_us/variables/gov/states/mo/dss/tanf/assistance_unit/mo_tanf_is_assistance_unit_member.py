from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    linked_parents,
    tax_unit_parent_paths,
)


class mo_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF assistance unit member"
    definition_period = MONTH
    reference = (
        "https://my.mo.gov/cms_fsd?id=kb_article_view&sys_kb_id=98e1ef0c1b543650ba12657ae54bcbd1",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-35/",
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-300",
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # Per DSS Manual 0210.005.10, the assistance unit contains the
        # dependent child(ren) and their parent(s) or caretaker relative.
        # Household members who are not dependent children — including
        # siblings age 19 and over — are excluded from the unit's needs.
        # Per 13 CSR 40-2.310(1)(F), SSI recipients are excluded entirely:
        # neither their needs nor their income count. Reported receipt
        # (receives_ssi) also excludes, covering people the model computes
        # as $0. Their resources are excluded in
        # mo_tanf_countable_resources when assets are attributed at the
        # person level.
        # Not modeled: DSS Manual 0210.005.10 also excludes State
        # Supplemental Payment (SP) and Supplemental Aid to the Blind
        # (SAB) recipients; the regulation names only SSI, and SP/SAB
        # receipt is not observable in microdata.
        is_ssi_recipient = (person("ssi", period) > 0) | person("receives_ssi", period)
        dependent_child = person("mo_tanf_dependent_child", period)
        eligible_child = dependent_child & ~is_ssi_recipient
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        non_parent = person("mo_tanf_is_non_parent_caretaker", period.this_year)
        unknown_child, tax_unit_parent = tax_unit_parent_paths(
            person, period, dependent_child
        )
        presumed_parent = head_or_spouse & ~is_dependent & unknown_child
        # A parent can establish a case when their only dependent child
        # receives SSI. The child is excluded from the grant's unit size.
        linked_parent = linked_parents(
            person, period.this_year, dependent_child, same_spm_unit=True
        )
        parent_member = (
            (presumed_parent | tax_unit_parent | linked_parent)
            & ~non_parent
            & ~is_ssi_recipient
        )
        npcr = person("mo_tanf_non_parent_caretaker", period)
        npcr_included = person.spm_unit("mo_tanf_non_parent_caretaker_included", period)
        return eligible_child | parent_member | (npcr & npcr_included)
