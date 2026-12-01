from policyengine_us.model_api import *


class mo_tanf_income_for_need_test(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri TANF income for Standard of Need test"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/13csr/13c40-2.pdf#page=36",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-010-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-25/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/",
    )
    defined_for = StateCode.MO

    def formula(spm_unit, period, parameters):
        gov = parameters(period).gov
        p = gov.states.mo.dss.tanf.earned_income_disregard.two_thirds_disregard
        # 13 CSR 40-2.310(11): the Standard of Need test counts total
        # income "without application of the earned income disregards
        # provided for in paragraphs (9)(A)2.-5." — no work expense,
        # $30 plus one-third, $30-only, or dependent care deduction.
        # The student-child and teen-parent exemptions of (9)(A)1. and
        # 6. are not suspended; they are already excluded from
        # mo_tanf_gross_earned_income. The (9)(C)1. six-month calendar
        # limit on the student exemption and the (9)(C)2. pass-through
        # of the $30 plus one-third disregard for persons who received
        # TA in one of the four preceding months require month-level
        # history and are not modeled.
        gross_earned = spm_unit("mo_tanf_gross_earned_income", period)
        gross_unearned = spm_unit("mo_tanf_gross_unearned_income", period)
        person = spm_unit.members
        member = person("mo_tanf_is_assistance_unit_member", period)
        exempt = person("is_mo_tanf_earned_income_exempt", period)
        counted = member & ~exempt
        earned = person("tanf_gross_earned_income", period)

        # DSS Manual 0210.015.25 caps expenses at income from the same
        # source. Treat an override of a person's total as a single amount.
        sources = getattr(gov.hhs.tanf.cash.income.sources, "earned", ())
        source_income = [person(source, period) for source in sources]
        nonnegative_earned = where(
            earned == sum(source_income),
            sum(max_(amount, 0) for amount in source_income),
            max_(earned, 0),
        )
        earned_by_member = nonnegative_earned * counted

        # Unit earnings supplied without a person breakdown use unit enrollment.
        signed_member_total = spm_unit.sum(earned * counted).astype(gross_earned.dtype)
        unattributed = gross_earned - signed_member_total
        earned_after_expenses = max_(spm_unit.sum(earned_by_member) + unattributed, 0)
        enrolled = spm_unit("is_tanf_enrolled", period)
        eligible_unattributed = where(enrolled, max_(unattributed, 0), 0)

        months_used = person("mo_tanf_two_thirds_disregard_months_used", period)
        qualifies = person("mo_tanf_qualifies_for_two_thirds_disregard", period)
        eligible_earned = (
            spm_unit.sum(earned_by_member * qualifies * (months_used < p.max_months))
            + eligible_unattributed
        )
        disregard = min_(eligible_earned, earned_after_expenses) * p.percentage
        return earned_after_expenses - disregard + gross_unearned
