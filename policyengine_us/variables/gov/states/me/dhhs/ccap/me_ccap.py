from policyengine_us.model_api import *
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
