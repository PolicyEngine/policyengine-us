from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_childcare_bill,
)


def care_of_children_under_13(spm_unit, period):
    """What the family pays for care that HUD's child care deduction covers.

    24 CFR 5.603 counts the care of children under 13. An older child who
    can't care for themselves keeps main's treatment: that care can be a
    disability assistance expense, which has a rule of its own.
    """
    paid = spm_unit("childcare_expenses", period)
    person = spm_unit.members
    age = person("age", period)
    share = np.mean(
        [
            each_age_in_month(person, month) < 13
            for month in period.get_subperiods(MONTH)
        ],
        axis=0,
    )
    minor = (age < 18) | (share > 0)
    needs_care = (
        person("is_disabled", period)
        | person("is_incapable_of_self_care", period)
        | person("has_developmental_delay", period)
    )
    share = where(minor & needs_care, 1, share)
    too_old = minor & (share < 1)
    has_older_child = spm_unit.any(too_old)
    largest_share = spm_unit.max(share)
    none_counts = has_older_child & (largest_share == 0)

    # A bill for the whole home doesn't say who is in care. Beside a younger
    # child only a charge entered for the older child itself comes off. A
    # teen parent's charge can be the baby's bill.
    is_parent = (
        person("is_parent", period)
        | (person("own_children_in_household", period) > 0)
        | (linked_child_count(person, period) > 0)
    )
    own_charge = too_old & ~is_parent & reports_childcare_charge(person, period)
    left_out = spm_unit.sum(
        person("pre_subsidy_childcare_expenses", period) * own_charge * (1 - share)
    )
    bill = max_(
        get_childcare_bill(spm_unit, period, minors_only=True),
        spm_unit("spm_unit_pre_subsidy_childcare_expenses", period),
    )
    # A subsidy can have paid a part of either child's bill, so the younger
    # children's bill is only a ceiling for what the family pays.
    ceiling = max_(bill - left_out, 0)
    # An unassigned bill can cover the child with the most qualifying months.
    unassigned = where(has_older_child, paid * largest_share, paid)
    # An itemized charge limits the bill but doesn't extend the months
    # for which the family's net payment qualifies.
    paid = where(left_out > 0, min_(unassigned, ceiling), unassigned)
    return where(none_counts, 0, paid)


class hud_adjusted_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD adjusted income"
    unit = USD
    documentation = "Adjusted income for HUD programs"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-24/section-5.611",
        "https://www.ecfr.gov/current/title-24/section-5.603",
    )

    def formula(spm_unit, period, parameters):
        # Extract annual income.
        income = spm_unit("hud_annual_income", period)
        # Dependents per 24 CFR 5.603: under-18, disabled, or full-time
        # student members other than the head or spouse.
        dependent_count = add(spm_unit, period, ["is_hud_dependent"])
        # Identify if elderly or disabled.
        elderly_disabled = spm_unit("is_hud_elderly_disabled_family", period)
        # Extract childcare expenses.
        # 24 CFR 5.603(b) limits the child care deduction under 24 CFR
        # 5.611(a)(4) to care of children under 13.
        # Per 24 CFR 5.611(a)(4), the deduction for employment-enabling
        # childcare cannot exceed the employment income included in annual
        # income.
        earned_income = spm_unit("hud_countable_earned_income", period)
        childcare_ded = min_(
            care_of_children_under_13(spm_unit, period), max_(earned_income, 0)
        )
        # Medical and disability assistance expenses per 24 CFR 5.611(a)(3):
        # the sum of unreimbursed medical expenses (elderly or disabled
        # families only) and attendant care expenses for disabled members
        # (any family), deductible to the extent the sum exceeds a share of
        # annual income. The attendant care portion cannot exceed the
        # employment income it enables (24 CFR 5.611(a)(3)(ii)).
        ded = parameters(period).gov.hud.adjusted_income.deductions
        moop = spm_unit("hud_medical_expenses", period)
        attendant_care = add(spm_unit, period, ["care_expenses"])
        capped_attendant_care = min_(attendant_care, max_(earned_income, 0))
        health_and_care_expenses = moop * elderly_disabled + capped_attendant_care
        moop_threshold = ded.moop.threshold * income
        moop_ded = max_(0, health_and_care_expenses - moop_threshold)
        # Add dependent and elderly disabled deductions.
        dependent_ded = ded.dependent.amount * dependent_count
        elderly_disabled_ded = ded.elderly_disabled.amount * elderly_disabled
        # Calculate and return adjusted income, non-negative.
        return max_(
            income - dependent_ded - elderly_disabled_ded - childcare_ded - moop_ded,
            0,
        )
