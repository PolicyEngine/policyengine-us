from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period

DAYS_IN_YEAR = 365


class oh_liheap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Ohio HEAP annual countable household income"
    defined_for = StateCode.OH
    reference = (
        # Sections E-2.2-2.3 and Appendices XI, XII and XXIII.
        # PDF pages 7-8, 56-57, 73-75
        "https://irp.cdn-website.com/aa88b0b1/files/uploaded/2022-24%20ATTACHMENT%202022-2023%20EAP%20Guidelines%20%281%29.pdf#page=7",
        # FY2026 plan section 1.9 income-source checklist.
        # PDF pages 5-7
        "https://dam.assets.ohio.gov/image/upload/v1769700600/development.ohio.gov/individual/energyassistance/DETAILED_MODEL_PLAN_LIHEAP__10_01_2025.pdf#page=5",
        # 2025-2026 application Household Deductions Section; VA disabilities excluded.
        "https://www.clevelandohio.gov/sites/clevelandohio/files/aging/Home%20repair%20Applications/2025-2026_HEAP_application_B_W.pdf#page=7",
        # 2026-2027 Guidelines, section E-2: 30-day or 12-month income.
        # PDF pages 6-8
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.liheap.income
        person = spm_unit.members
        # Tax-unit dependency approximates the policy's dependent-minor test.
        dependent_minor = (person("age", period) < p.adult_age) & person(
            "is_tax_unit_dependent", period
        )
        # Keep the existing net business inputs without another expense
        # deduction. Section E-2.3 counts a reported business loss as zero, and
        # each source is floored at zero so a loss in one source cannot offset
        # another.
        income = 0
        for sources in [p.sources.earned, p.sources.unearned]:
            for source in sources:
                income = income + max_(person(source, period), 0)
        # Guidelines E-2.2 (page 7) count the income of members 18 or older and
        # a minor's SS/SSDI paid to an adult payee; a child's SSI and other
        # income are not counted. The FY2026 plan (page 6) excludes only
        # "Earned income of a child under the age of 18"; the Guidelines govern.
        social_security = max_(person("social_security", period), 0)
        counted = where(dependent_minor, 0, income) + social_security
        # Nonqualified members' income is not prorated or excluded.
        # Compare net amounts so recent deductions are not taken twice.
        # Whole-dollar document processing is not modeled.
        # Existing estate/financial inputs cannot capture all principal payouts,
        # nonretirement investment draws, royalties, or legal settlements, and
        # no input holds Utility Assistance income (Appendix XXIII, page 73).
        # Guidelines Appendix XXIII (page 74) and the application (page 7)
        # deduct child support paid and health, dental, vision, prescription
        # plan, and Medicare premiums, including premiums withheld before tax
        # (Appendix XII, page 57); the FY2026 plan (page 6) counts Social
        # Security "Excluding MediCare deduction". Non-taxable Health Care
        # Spending Accounts (Appendix XI, page 56) use the HSA payroll input,
        # which holds employee deferrals only; no input holds health FSA
        # deferrals. The deduction inputs are disjoint, so nothing is deducted
        # twice. Spenddown, disability premium, legal-fee, and work-expense
        # reimbursement deductions (Appendix XXIII, pages 74-75) have no input.
        deductions = add(spm_unit, period, p.deductions)
        annual = max_(spm_unit.sum(counted) - deductions, 0)
        # Start with the July 2025 application, as for sources and deductions.
        if period.start < (2025, 7, 1):
            return annual
        # An entry describes one year. Core would carry it into later ones.
        name = "oh_liheap_recent_income"
        if not has_input_for_period(spm_unit.simulation, name, period):
            return annual
        recent = spm_unit(name, period)
        # The 2026-2027 Guidelines (page 8) print 30-day limits that are the
        # annual limits x 30 / 365: $97,546 a year and $8,017.48 in 30 days.
        # Page 8 also says that "whole dollar amounts are to be used without
        # rounding". Drop the cents of the 30-day entry before annualising,
        # then drop the cents of the annualized amount. That keeps a household
        # at a printed 30-day limit eligible without rounding up over it.
        annualized = np.floor(
            np.floor(recent.astype(np.float64))
            * DAYS_IN_YEAR
            / p.recent_income_days
        )
        return where(recent >= 0, min_(annual, annualized), annual)
