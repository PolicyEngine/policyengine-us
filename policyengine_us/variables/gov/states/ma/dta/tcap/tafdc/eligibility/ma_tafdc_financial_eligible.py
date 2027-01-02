from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ma_tafdc_financial_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) due to income"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-260",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-281",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # 106 CMR 704.260(B)(1)(c) excludes income disregarded under
        # 704.270, 704.275, 704.280 and 704.281. An explicit enrollment
        # answer overrides reported receipt only for that filing unit.
        enrolled = where(
            reported(spm_unit, "is_tanf_enrolled", period),
            spm_unit("is_tanf_enrolled", period),
            spm_unit("receives_tanf", period),
        )
        # For clients without a duration, apply 704.281(B) for eligibility.
        # The grant's default six months do not establish unused months.
        person = spm_unit.members
        months = person("ma_tafdc_full_disregard_months", period.this_year)
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        # With monthly pay, count the entered full months from January.
        # Once used, 704.281(B) applies to that month's earnings alone.
        # Keep the grant's averaging for earnings supplied only annually.
        monthly_pay = reported(person, "ma_tcap_gross_earned_income", period)
        disregard = parameters(
            period
        ).gov.states.ma.dta.tcap.tafdc.earned_income_disregard.full_disregard
        full_month = (
            period.start.month <= min_(months, disregard.applicable_months)
        ) & person("ma_tafdc_full_earned_income_disregard_eligible", period.this_year)
        partial = person("ma_tafdc_partially_disregarded_earned_income", period)
        earned = where(
            (months >= 0) & ~monthly_pay,
            person("ma_tafdc_countable_earned_income", period),
            where(full_month, 0, partial) * in_unit,
        )
        unearned = spm_unit("ma_tafdc_countable_unearned_income", period)
        total_countable_income = where(
            enrolled,
            spm_unit.sum(earned) + unearned,
            spm_unit("ma_tafdc_applicable_income_for_financial_eligibility", period),
        )
        # PolicyEngine's payment standard is built from the TAFDC income-limit
        # (Need Standard) tables, so it is the applicable Need Standard for this
        # test. Per 106 CMR 704.260, the filing unit is financially eligible
        # when total countable income "does not exceed" (is equal to or less
        # than) the applicable Need Standard, so the boundary is inclusive.
        payment_standard = spm_unit("ma_tafdc_payment_standard", period)

        return total_countable_income <= payment_standard
