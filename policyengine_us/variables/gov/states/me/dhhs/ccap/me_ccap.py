from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    identified_parent,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_outside_family import (
    monthly_status,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.copay.me_ccap_parent_fee import (
    ward_fees,
)


class me_ccap(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine Child Care Affordability Program benefit"
    unit = USD
    definition_period = MONTH
    defined_for = "me_ccap_eligible"
    reference = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=26"

    def formula(spm_unit, period, parameters):
        return _award(spm_unit, period, parameters, limit_to_family=False)

    def formula_2020_01_01(spm_unit, period, parameters):
        full_year = parameters(
            f"{period.start.year}-12-01"
        ).gov.states.me.dhhs.ccap.income.use_parent_ids
        return _award(spm_unit, period, parameters, limit_to_family=full_year)


def reports_own_care(person, year):
    # An adult who can care for themselves pays for care and does not receive it.
    capable = ~person("is_incapable_of_self_care", year)
    payer = person("is_tax_unit_head_or_spouse", year) | (
        capable & ((person("age", year) >= 18) | identified_parent(person, year))
    )
    return reports_childcare_charge(person, year) & ~payer


def _award(spm_unit, period, parameters, limit_to_family):
    parent_fee = spm_unit("me_ccap_parent_fee", period)

    person = spm_unit.members
    is_eligible_child = person("me_ccap_eligible_child", period)
    if limit_to_family:
        is_eligible_child = is_eligible_child & person("me_ccap_family_member", period)
    weekly_market_rate = person("me_ccap_market_rate", period)
    weekly_to_monthly = WEEKS_IN_YEAR / MONTHS_IN_YEAR
    max_reimbursement = (
        spm_unit.sum(weekly_market_rate * is_eligible_child) * weekly_to_monthly
    )

    actual_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    year = period.this_year
    entered = reports_own_care(person, year)
    if entered.any():
        # Compare annual bills in cents before converting to monthly amounts.
        # A partial breakdown leaves the pooled family bill in place.
        charges = where(entered, person("pre_subsidy_childcare_expenses", year), 0)
        total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        matches = np.rint(spm_unit.sum(charges.astype(np.float64)) * 100) == np.rint(
            total.astype(np.float64) * 100
        )
        # A 13-year-old may still be in the 12-month eligibility period
        # (10-148 C.M.R. ch. 6 §3.A.6 and 45 CFR 98.21(a)(1)(ii)(F)).
        # Definition 22 covers ages 13 to 18 when incapable of self-care.
        limits = parameters(period).gov.states.me.dhhs.ccap.age_limit
        age = person("age_in_month", period)
        may_be_covered = (
            person("is_tax_unit_dependent", year)
            & person("is_ccdf_immigration_eligible_child", year)
            & ~monthly_status(person, period, "me_ccap_outside_family")
            & (
                (age < limits.child + 1)
                | (
                    person("is_incapable_of_self_care", year)
                    & (age < limits.special_needs)
                )
            )
        )
        if limit_to_family:
            may_be_covered &= person("me_ccap_family_member", period)
        eligible = (
            spm_unit.sum(charges * (is_eligible_child | may_be_covered))
            / MONTHS_IN_YEAR
        )
        actual_expenses = where(
            spm_unit.any(entered) & matches,
            min_(actual_expenses, eligible),
            actual_expenses,
        )
    capped_expenses = min_(actual_expenses, max_reimbursement)
    combined = max_(capped_expenses - parent_fee, 0)
    charge = person("me_ccap_ward_charge", period)
    separate = spm_unit.any(charge > 0)
    if not separate.any():
        return combined
    fees, payable = ward_fees(spm_unit, period, parameters)
    capped = min_(charge, weekly_market_rate * weekly_to_monthly)
    payments = where(payable, max_(capped - fees, 0), 0)
    return where(separate, spm_unit.sum(payments), combined)
