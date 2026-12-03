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
        person = spm_unit.members
        year = period.this_year
        eligible = person("ut_ccap_eligible_child", period)
        annual_bill = person("pre_subsidy_childcare_expenses", year)
        separate_charges = person("ut_ccap_provider_charge_reported", year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)

        weekly_hours = person("ut_ccap_weekly_care_hours", period)
        is_child = person("is_child", year)
        any_child_reported = spm_unit.project(
            spm_unit.any(is_child & (weekly_hours != -1))
        )
        # When hours are available, share an undivided bill among eligible
        # children needing care. Keep the usual split if no child reports hours.
        recipients = where(any_child_reported, eligible & (weekly_hours != 0), is_child)
        pooled_charge = spm_unit.project(unit_bill / max_(spm_unit.sum(recipients), 1))
        use_pooled_charge = spm_unit.project(
            (unit_bill > 0) & ~spm_unit.any(separate_charges)
        )
        annual_bill = where(use_pooled_charge, pooled_charge * recipients, annual_bill)

        # R986-700-713 caps each child's charge at the applicable payment limit.
        payment_cap = person("ut_ccap_market_rate", period)
        reimbursement = spm_unit.sum(
            min_(annual_bill / MONTHS_IN_YEAR, payment_cap) * eligible
        )
        copay = spm_unit("ut_ccap_copay", period)
        return max_(reimbursement - copay, 0)
