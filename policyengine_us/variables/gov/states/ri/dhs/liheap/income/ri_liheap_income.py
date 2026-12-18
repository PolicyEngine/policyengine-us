from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare._childcare_bill_share import (
    childcare_bill_share,
)


class ri_liheap_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Rhode Island LIHEAP countable income"
    defined_for = StateCode.RI
    reference = (
        # Manual sections III.E-H
        # PDF pages 14-21
        "https://ripuc.ri.gov/eventsactions/docket/4290-DHS-DR-PUC%203-6%20attachment%20LIHEAP%20Manual%202020%20-%20Final.pdf#page=14",
        # Plan sections 1.8-1.9
        # PDF pages 5-7
        "https://liheapch.acf.gov/docs/2026/state-plans/RI_Plan_2026.pdf#page=5",
        # Application instructions (Appendix H), May 2025 (FY2026) and
        # July 2026 (FY2027)
        "https://dhs.ri.gov/media/9671/download?language=en#page=2",
        "https://dhs.ri.gov/media/12306/download?language=en#page=2",
        # Rental Income Reported Form (Appendix M), May 2025
        "https://dhs.ri.gov/media/9701/download?language=en#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.liheap.income
        person = spm_unit.members
        age = person("age", period)
        # The FY2026 (Appendix H) and FY2027 application instructions (p2)
        # exclude the income of every full-time student aged 18-23. The 2019
        # manual (III.G p20) excluded only a child who was not the household
        # head; the current instructions govern.
        exempt_student = (age < p.student_age_limit) & person(
            "is_full_time_student", period
        )
        counted_person = (age >= p.minimum_income_age) & ~exempt_student
        # Manual III.H (page 20) counts self-employment at 60% of gross receipts
        # (a 40% deduction). The model has only net business income and counts it
        # in full, as ks_liheap_countable_earned_income does; this matches the
        # manual only when expenses are 40% of receipts, overstates countable
        # income when expenses are lower and understates it when they are higher.
        # No gross-receipts or business-expense input is added. Each source is
        # floored at zero, so a loss in one source cannot offset another.
        earnings = 0
        for source in p.sources.earned:
            earnings = earnings + max_(person(source, period), 0)
        other_income = 0
        for source in p.sources.unearned:
            other_income = other_income + max_(person(source, period), 0)
        rental_income = (
            max_(person("rental_income", period), 0)
            + max_(person("farm_rent_income", period), 0)
        ) * p.rental_income_rate
        # Rental inputs approximate reported gross rents; model data may
        # instead contain net rents. No new gross-rental input is introduced.
        household_income = spm_unit.sum(
            (earnings + other_income + rental_income) * counted_person
        )
        interest = spm_unit.sum(
            max_(person("interest_income", period), 0) * counted_person
        )
        countable_interest = max_(interest - p.interest_exclusion, 0)
        # The annual tanf aggregate includes ri_works and applies take-up;
        # ri_works alone is the entitlement a nonrecipient could get. The
        # household grant is counted once, not once per member.
        tanf = spm_unit("tanf", period)
        income = household_income + countable_interest + tanf
        deductions = add(spm_unit, period, p.deduction_sources)
        # Manual III.H (page 21) deducts child day care that no subsidy pays
        # for, and separately deducts handicapped or geriatric day care as
        # documented by proof of payment. The bill of an 18-year-old who can't
        # care for themselves is the second kind, net of any subsidy.
        childcare = spm_unit("childcare_expenses", period)
        child_share = childcare_bill_share(spm_unit, period, person("is_child", period))
        adult_share = max_(
            spm_unit("dependent_care_share_of_childcare_bill", period) - child_share, 0
        )
        subsidies = spm_unit("child_care_subsidies", period)
        childcare_deduction = childcare * (
            where(subsidies == 0, child_share, 0) + adult_share
        )
        # Adult daycare/nursing-home attribution cannot be isolated reliably
        # from broader care inputs, and Medicare prescription costs have no
        # input.
        return max_(income - deductions - childcare_deduction, 0)
