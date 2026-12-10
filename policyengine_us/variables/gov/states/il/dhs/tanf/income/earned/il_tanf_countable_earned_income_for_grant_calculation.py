from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_payment_level_for_initial_eligibility import (
    il_tanf_regional_with_adult_payment_level,
)


class il_tanf_countable_earned_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable earned income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15882",
        "https://www.dhs.state.il.us/page.aspx?item=15885",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf

        countable_gross_earned_income = spm_unit(
            "il_tanf_countable_gross_earned_income", period
        )
        childcare_deduction = spm_unit("il_tanf_childcare_deduction", period)
        adjusted_earned_income = max_(
            countable_gross_earned_income - childcare_deduction, 0
        )

        person = spm_unit.members
        status = person("immigration_status", period.this_year)
        excluded_parent = (
            person("is_tax_unit_head_or_spouse", period)
            & (status == status.possible_values.LEGAL_PERMANENT_RESIDENT)
            & ~person("il_tanf_immigration_status_eligible_person", period)
        )
        gross_excluded_earnings = spm_unit.sum(
            excluded_parent * person("il_tanf_gross_earned_income", period)
        )
        # Share the unit's childcare deduction by each group's share of wages.
        gross = countable_gross_earned_income
        excluded_share = min_(
            max_(gross_excluded_earnings, 0) / where(gross > 0, gross, 1), 1
        )
        excluded_earnings = excluded_share * adjusted_earned_income
        included_earnings = adjusted_earned_income - excluded_earnings
        disregard = p.income.disregard.rate * included_earnings

        # Divert a per-person share of the payment level for the combined
        # size to parents excluded by the lawful permanent resident wait.
        excluded_count = spm_unit.sum(excluded_parent)
        unit_size = spm_unit("il_tanf_assistance_unit_size", period)
        combined_size = unit_size + excluded_count
        payment_level = p.payment_level
        regional_in_effect = getattr(payment_level, "regional_in_effect", None)
        if regional_in_effect is None:
            combined_payment = 0
        elif regional_in_effect:
            combined_payment = il_tanf_regional_with_adult_payment_level(
                spm_unit, period, payment_level.regional, combined_size
            )
        else:
            combined_fpg = il_tanf_monthly_fpg(
                spm_unit, period, parameters, combined_size
            )
            combined_payment = np.floor(payment_level.rate * combined_fpg + 0.5)
        diversion = combined_payment * excluded_count / max_(combined_size, 1)
        countable_excluded = max_(excluded_earnings - diversion, 0)
        return max_(included_earnings - disregard, 0) + countable_excluded
