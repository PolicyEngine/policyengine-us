from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    non_parent_caretaker,
    parents_by_count,
    parents_of,
    tax_unit_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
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
        # Recipients of SSI, Supplemental Payments or Supplemental Aid to the
        # Blind are excluded entirely: neither their needs nor their income
        # count (13 CSR 40-2.310(1)(F); DSS Manual 0210.005.10). Their
        # resources are excluded in mo_tanf_countable_resources when assets
        # are attributed at the person level.
        excluding_benefit = person("mo_tanf_receives_excluding_benefit", period)
        dependent_child = person("mo_tanf_dependent_child", period)
        eligible_child = dependent_child & ~excluding_benefit
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        # The dependent-flag guard keeps adult children who are claimed as
        # tax dependents from being counted as caretakers when the spouse
        # inference ranks them as the second adult.
        # 13 CSR 40-2.300(5)(C) admits only natural or adoptive parents,
        # and a stepparent's needs are not taken into account per
        # 2.310(8)(B)1.D.(II); the tax-unit structure cannot distinguish
        # a stepparent from a parent when child parent ids are unknown.
        # When known ids name a stepparent, use the
        # mo_tanf_parent_1_is_biological_or_adoptive and
        # mo_tanf_parent_2_is_biological_or_adoptive inputs. An excluded
        # stepparent's income is deemed in mo_tanf_deemed_stepparent_income.
        # The caretaker test looks for any dependent child in the home, not
        # only a payable one. Per DSS Manual 0210.005.05, "when the only
        # child in the EU receives SSI, explore Temporary Assistance (TA)
        # eligibility for the payee and/or second parent" — the SSI child
        # is excluded from the unit's needs but still establishes the case
        # for the caretaker.
        # A child who fails the citizenship and immigration rules does not
        # establish it: the manual makes mandatory the parents "of one or
        # more of the eligible children".
        case_child = dependent_child & person(
            "mo_tanf_immigration_status_eligible", period
        )
        has_dependent_child = person.tax_unit.any(case_child)
        caretaker = (
            head_or_spouse & ~is_dependent & ~excluding_benefit & has_dependent_child
        )
        # A parent is a mandatory member (DSS Manual 0210.005.05). A
        # non-parent caretaker relative or legal guardian is an optional
        # member: excluded when a parent is in the home or when not needy,
        # and otherwise included per mo_tanf_non_parent_caretaker_included
        # (13 CSR 40-2.300(5)(D); DSS Manual 0210.005.15 and 0210.005.35).
        non_parent = non_parent_caretaker(person, period, dependent_child)
        parent = person("mo_tanf_is_parent_of_dependent_child", period.this_year)
        unknown_child = case_child & ~has_parent_ids(person, period.this_year)
        # Known parent ids take precedence over the legacy head/spouse proxy.
        # Preserve that proxy when a child's two parent ids are unknown.
        own_parent = tax_unit_parent(person, period, dependent_child, case_child)
        presumed_parent = own_parent | person.tax_unit.any(unknown_child)
        parent_caretaker = caretaker & ~non_parent & presumed_parent
        # Membership as a parent does not depend on who claims whom for
        # taxes. 13 CSR 40-2.300(5)(C) and the Combined IM Policy Manual
        # 4.2.2 (formerly DSS Manual 0210.005.05) make the "Biological or
        # adoptive parents of one or more of the eligible children"
        # mandatory members, so a parent claimed as someone else's tax
        # dependent, such as a 20-year-old mother claimed by her own mother,
        # is a member too. These are the same people
        # mo_tanf_non_parent_caretaker treats as a parent in the home, less
        # those on SSI.
        # A parent who is a dependent child is a member as an eligible child
        # instead, with their own parent as the caretaker. For a minor
        # parent (under 18, including the month of turning 18), the
        # manual's minor parent provision (4.2.4; formerly 0210.005.30) lets
        # that three-generation family file as one assistance group. For an
        # 18-year-old parent in secondary school, Max's d1049 approves
        # interpretation (i): her, her baby and her own parent form one unit.
        other_parent = (
            own_parent
            & ~non_parent
            & ~dependent_child
            & ~excluding_benefit
            & has_dependent_child
        )
        # A child's parent ids also find a parent who files a separate return
        # but shares the child's home and SPM unit. An explicit false parent
        # flag still rules that person out.
        linked_parent = (
            parents_of(
                person,
                period,
                case_child,
                person.spm_unit.reference_entity.members_entity_id,
            )
            & parent
            & ~non_parent
            & ~excluding_benefit
        )
        # Counts can identify a parent filing separately. Keep the existing
        # treatment under 19 because the student parent's earnings exemption
        # identifies a parent on another return only by ID.
        adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.student
        counted_parent = (
            parents_by_count(person, period, case_child)
            & (person("age_in_month", period) >= adult_age)
            & ~non_parent
            & ~excluding_benefit
        )
        npcr = person("mo_tanf_non_parent_caretaker", period)
        npcr_included = person.spm_unit("mo_tanf_non_parent_caretaker_included", period)
        return (
            eligible_child
            | parent_caretaker
            | other_parent
            | linked_parent
            | counted_parent
            | (npcr & npcr_included)
        )
