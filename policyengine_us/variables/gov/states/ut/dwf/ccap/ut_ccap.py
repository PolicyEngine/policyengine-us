from policyengine_us.model_api import *


class ut_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Utah CCAP benefit amount"
    definition_period = MONTH
    defined_for = "ut_ccap_eligible"
    reference = (
        # PDF pages 3 and 6
        "https://jobs.utah.gov/occ/provider/r986700.pdf#page=3",
        "https://jobs.utah.gov/customereducation/services/childcare/occsubsidyfact.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        monthly_bill = spm_unit.members("pre_subsidy_childcare_expenses", period)
        return _benefit_after_copay(spm_unit, period, monthly_bill)

    def formula_2022_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        is_child = person("is_child", year)
        bill_share = person("pre_subsidy_childcare_expenses", year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        has_hours = is_child & (person("childcare_hours_per_week", year) > 0)
        children_in_care = spm_unit.sum(has_hours)

        # Matching the standard split identifies a pooled bill. Spread it
        # across children in care when the unit reports hours.
        child_count = spm_unit.sum(is_child)
        generic_share = spm_unit.project(unit_bill / max_(child_count, 1)) * is_child
        matches_generic_split = bill_share == generic_share.astype(bill_share.dtype)
        reallocate = spm_unit.project(
            (unit_bill > 0)
            & (children_in_care > 0)
            & spm_unit.all(matches_generic_split)
        )
        bill_per_child_in_care = spm_unit.project(unit_bill / max_(children_in_care, 1))
        pooled_share = (bill_per_child_in_care * has_hours).astype(bill_share.dtype)
        annual_bill = where(reallocate, pooled_share, bill_share)
        return _benefit_after_copay(spm_unit, period, annual_bill / MONTHS_IN_YEAR)


def _benefit_after_copay(spm_unit, period, monthly_bill):
    # R986-700-713 caps each child's billed rate at the Table 3 market rate.
    # The hourly-unit-cost path and CCQS Enhanced Subsidy Grant are not modeled.
    person = spm_unit.members
    eligible = person("ut_ccap_eligible_child", period)
    market_rate = person("ut_ccap_market_rate", period)
    reimbursement = spm_unit.sum(min_(monthly_bill, market_rate) * eligible)
    copay = spm_unit("ut_ccap_copay", period)
    return max_(reimbursement - copay, 0)
