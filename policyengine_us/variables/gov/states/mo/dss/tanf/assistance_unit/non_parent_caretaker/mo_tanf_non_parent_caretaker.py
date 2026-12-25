from policyengine_us.model_api import *


class mo_tanf_non_parent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF non-parent caretaker considered for the assistance unit"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-300",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-35/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-40/",
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-1994-title42-section606&num=0&edition=1994",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # DSS Manual 0210.005.35: an NPCR who receives SSI, SSI-SP or SP
        # cannot have their needs and income included. SP receipt is not
        # observable (see mo_tanf_is_assistance_unit_member).
        is_ssi_recipient = (person("ssi", period) > 0) | person("receives_ssi", period)
        # A caretaker who fails the citizenship and immigration rules cannot be
        # included either, so an eligible spouse is considered instead.
        # Neither can one whose children all fail those rules.
        status_eligible = person("mo_tanf_immigration_status_eligible", period)
        case_child = person("mo_tanf_dependent_child", period) & status_eligible
        candidate = (
            person("mo_tanf_non_parent_caretaker_relative", period)
            & person.tax_unit.any(case_child)
            & ~is_ssi_recipient
            & status_eligible
        )
        # One caretaker relative per married couple. This is an
        # interpretation: no Missouri source addresses two spouses who are
        # both relatives of the child. DSS Manual 0210.005.35 budgets "the
        # NPCR" together with "his/her spouse" and treats the spouse as a
        # separate person whose absence or SSI makes the NPCR needy. The
        # AFDC definition Missouri's rules descend from covered "the needs
        # of the relative with whom any dependent child is living (and the
        # spouse of such relative ... if such relative is the child's
        # parent ...)" (42 U.S.C. 606(b), 1994 edition), adding the spouse
        # only for a parent. So the other spouse enters only the neediness
        # budget. Take the tax-unit head, or the spouse when the head
        # cannot be included.
        head = person("is_tax_unit_head", period.this_year)
        head_is_candidate = person.tax_unit.any(candidate & head)
        return candidate & (head | ~head_is_candidate)
