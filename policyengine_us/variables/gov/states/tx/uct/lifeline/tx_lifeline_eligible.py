from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    whole_dollar_ratio_limit,
)


class tx_lifeline_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Texas Lifeline supplement"
    documentation = (
        "Texas uses the federal Lifeline test with its own income limit. "
        "It also counts programs such as CHIP and energy aid, reported CHIP or "
        "Medicaid coverage and a home in public housing. "
        "A CEAP benefit or a positive LIHEAP payment counts as energy aid. "
        "An amount entered for housing assistance, Medicaid or CHIP counts as well."
        " For a child on CHIP above the modeled income limit, enter true for "
        "has_chip_health_coverage_at_interview."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    # 16 TAC § 26.412(d)(1)-(2)
    reference = "https://www.puc.texas.gov/agency/rulesnlaws/subrules/telecom/26.412/26.412.pdf#page=2"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        texas_program = any_month(
            spm_unit, period, p.states.tx.uct.lifeline.categorical_eligibility
        )
        # An amount entered for one of these programs counts too. The calculated LIHEAP
        # total already includes Texas CEAP.
        for program in ("liheap", "housing_assistance", "medicaid", "chip"):
            if has_input_for_period(spm_unit.simulation, program, period):
                amount = add(spm_unit, period, [program]).astype(np.float64)
                texas_program = texas_program | (np.rint(amount * 100) > 0)
        # The Texas list also has the "National School Lunch Program -- Free
        # Lunch Program". free_school_meals holds two other kinds of free meals:
        # those of the pandemic waivers, which needed no approval for free lunch,
        # and reduced-price meals whose charge Texas pays. Leave both out.
        person = spm_unit.members
        # With no K-12 student, a positive meal amount must be reported.
        # Preschool lunches and migrant children: 7 CFR 210.10(p), 245.6(b)(8).
        in_school = person("is_in_k12_school", period)
        eligible = person("is_school_meal_categorically_eligible", period)
        category = spm_unit.any(in_school & eligible) | (
            ~spm_unit.any(in_school) & spm_unit.any(eligible)
        )
        ratio = spm_unit("school_meal_fpg_ratio", period)
        fpg = spm_unit("school_meal_fpg", period)
        limit = p.usda.school_meals.income.limit
        reduced_price_income = (
            ratio > whole_dollar_ratio_limit(limit.FREE, fpg, ratio.dtype)
        ) & (ratio <= whole_dollar_ratio_limit(limit.REDUCED, fpg, ratio.dtype))
        free_lunch = (
            (spm_unit("free_school_meals", period) > 0)
            & spm_unit("is_approved_for_free_or_reduced_price_school_meals", period)
            & (category | ~reduced_price_income)
        )
        return spm_unit("is_lifeline_eligible", period) | texas_program | free_lunch
