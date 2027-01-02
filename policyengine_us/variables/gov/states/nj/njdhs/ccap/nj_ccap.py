from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.ccap.eligibility.nj_ccap_activity_eligible import (
    meets_activity_requirements,
    use_earlier_estimate,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
)


class nj_ccap(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    unit = USD
    label = "New Jersey CCAP benefit amount"
    definition_period = MONTH
    defined_for = "nj_ccap_eligible"
    reference = (
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Max_CC_Payment_Rates.pdf#page=1",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-15-5-2",
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_15%20CHILD%20CARE%20SERVICES.PDF#page=85",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=14",
    )

    def formula(spm_unit, period, parameters):
        copay = spm_unit("nj_ccap_copay", period)
        person = spm_unit.members
        # Reported care days or hours establish participation independently
        # of the missing-hours pricing fallback.
        weekly_hours = person("childcare_hours_per_week", period.this_year)
        daily_hours = person("childcare_hours_per_day", period.this_year)
        monthly_days = person("childcare_attending_days_per_month", period.this_year)
        weekly_days = person("childcare_days_per_week", period.this_year)
        in_care = (
            (weekly_hours > 0)
            | (daily_hours > 0)
            | (monthly_days > 0)
            | (weekly_days > 0)
        )
        maximum = person("nj_ccap_maximum_monthly_benefit", period) * in_care
        family_bill = (
            annual_charge_cents(
                spm_unit("spm_unit_pre_subsidy_childcare_expenses", period.this_year)
            )
            / 100
        )
        # An automatic split of the family bill is not a reported charge.
        reported = reports_childcare_charge(person, period.this_year)
        charges = (
            annual_charge_cents(
                person("pre_subsidy_childcare_expenses", period.this_year)
            )
            / 100
        )
        receiving_care = maximum > 0
        if use_earlier_estimate(period):
            # Pool charges before the March 2024 chart. In January and
            # February the FFY 2022-24 plan still identifies excluded care.
            reported = reported & ~receiving_care & (period.start.year == 2024)
        active = person("nj_ccap_child_in_active_authorization", period)
        has_authorization = spm_unit.any(active)
        protected_only = has_authorization & ~meets_activity_requirements(
            spm_unit, period, parameters
        )
        # A capable parent can report the family bill even as a dependent.
        # Keep eligible children and dependents who need care.
        eligible_child = person("nj_ccap_eligible_child", period)
        incapable = person("is_incapable_of_self_care", period.this_year)
        parent = person("own_children_in_household", period.this_year) > 0
        sibling = (
            eligible_child
            | (person("is_child", period.this_year) & (incapable | ~parent))
            | (person("is_tax_unit_dependent", period.this_year) & incapable)
        )
        ambiguous_pooled = (
            protected_only
            & spm_unit.any(receiving_care & ~reported)
            & spm_unit.any((sibling | in_care) & ~active & ~reported)
        )
        if ambiguous_pooled.any():
            # Preserve the earlier pooled payment if the family qualified
            # then and the whole bill could belong to the protected place.
            ambiguous_pooled = ambiguous_pooled & ~meets_activity_requirements(
                spm_unit, period, parameters, pooled=True
            )
        itemized = spm_unit.any(reported & in_care)
        # A charge for an excluded sibling is outside the benefit even
        # without a schedule. A parent's entry can represent the family bill.
        excluded = sibling & ~eligible_child
        uncovered_charges = spm_unit.sum(
            where(
                reported & ~receiving_care & (in_care | excluded),
                max_(charges, 0),
                0,
            )
        )
        # Even if several prices are missing, the excess at a known
        # provider cannot be spent at a sibling's provider (CC-230).
        excess = spm_unit.sum(
            where(
                reported & receiving_care,
                max_(charges / MONTHS_IN_YEAR - maximum, 0),
                0,
            )
        )
        remaining_bill = max_(
            (family_bill - uncovered_charges) / MONTHS_IN_YEAR - excess, 0
        )
        # If only one child's charge is missing, the balance is that child's charge.
        missing = receiving_care & ~reported
        missing_count = spm_unit.sum(missing)
        # A parent's copy of the family bill is not a child's charge.
        balance = family_bill - spm_unit.sum(where(sibling & reported, charges, 0))
        unpriced_excluded = spm_unit.any(excluded & ~reported)
        missing_schedule = spm_unit.any(
            eligible_child
            & ~in_care
            & (
                (reported & (charges > 0))
                | (~reported & ~spm_unit.project(protected_only & unpriced_excluded))
            )
        ) & (family_bill > spm_unit.sum(where(sibling & in_care, max_(charges, 0), 0)))
        assign_balance = (
            (missing_count == 1)
            & spm_unit.any(missing & active)
            & spm_unit.any(receiving_care & reported)
            & (balance > 0)
            & ~spm_unit.any((sibling | in_care) & ~receiving_care & ~reported)
        )
        charges = where(
            missing & spm_unit.project(assign_balance),
            spm_unit.project(balance),
            charges,
        )
        incomplete = missing_schedule | (
            (missing_count > 0) & (balance > 0) & ~assign_balance
        )
        # CC-230 leaves each provider's excess with the parent. Apply the
        # family copayment once after capping each child's monthly charge.
        capped_charge = min_(max_(charges, 0) / MONTHS_IN_YEAR, maximum)
        ceiling = where(
            spm_unit.project(missing_schedule),
            where(reported & (charges == 0), 0, maximum),
            where(reported, capped_charge, maximum),
        )
        capped_expenses = where(
            itemized & ~incomplete,
            spm_unit.sum(capped_charge),
            min_(remaining_bill, spm_unit.sum(ceiling)),
        )
        # If every scheduled place is free, the remaining bill may pay
        # for eligible care without a schedule. Keep the pooled estimate.
        only_free = (
            spm_unit.any(receiving_care)
            & ~spm_unit.any(receiving_care & (~reported | (charges != 0)))
            & (family_bill > uncovered_charges)
            & ~unpriced_excluded
        )
        capped_expenses = where(
            only_free, min_(remaining_bill, spm_unit.sum(maximum)), capped_expenses
        )
        capped_expenses = where(ambiguous_pooled, 0, capped_expenses)
        return max_(capped_expenses - copay, 0)
