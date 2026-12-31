from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.cca.eligibility.sd_cca_income_eligible import (
    income_within_limit,
)

# Floating-point guard for the whole-dollar floor, not a policy value: it
# prevents exact whole-dollar results represented infinitesimally below the
# integer from flooring to the prior dollar.
ROUNDING_GUARD = 1e-4


class sd_cca_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Dakota CCA family co-payment"
    definition_period = MONTH
    defined_for = "sd_cca_eligible"
    reference = (
        "https://dss.sd.gov/docs/childcare/state_plan/2025-2027/2025-2027_State_Plan_original.pdf#page=47",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=42",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=43",
        "https://dss.sd.gov/docs/childcare/assistance/Sliding_Fee_Scale.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.copay
        # Income is floored at zero so a self-employment loss cannot produce a
        # negative co-payment.
        countable_income = max_(spm_unit("sd_cca_countable_income", period), 0)
        annual_fpg = spm_unit("sd_cca_fpg", period)
        monthly_fpg = annual_fpg / MONTHS_IN_YEAR
        # The co-payment is 5% of countable income above 170% of the federal
        # poverty level, and zero at or below that threshold.
        income_above_threshold = max_(
            countable_income - p.fpl_threshold * monthly_fpg, 0
        )
        copay = income_above_threshold * p.rate
        # The co-payment never exceeds 12% of countable income.
        copay = min_(copay, p.max_rate * countable_income)
        # BEES Section 9.2 rounds the monthly co-payment down to a whole dollar.
        copay = np.floor(copay + ROUNDING_GUARD)
        enrolled = spm_unit("is_sd_cca_enrolled", period)
        at_redetermination = spm_unit("sd_cca_at_redetermination", period)
        if p.phase_out_max_rate > 0:
            income_parameters = parameters(period).gov.states.sd.dss.cca.income
            annual_fpg_limit = (
                annual_fpg.astype(np.float64) * income_parameters.fpl_limit
            )
            starts_phase_out = at_redetermination & ~income_within_limit(
                spm_unit, period, income_parameters, annual_fpg_limit
            )
            gross_income = spm_unit("sd_cca_gross_income", period).astype(np.float64)
            # The fee must be a whole dollar strictly below the gross-income cap.
            phase_out_cap = max_(np.ceil(gross_income * p.phase_out_max_rate) - 1, 0)
            copay = where(starts_phase_out, min_(copay, phase_out_cap), copay)
        certified_copay = spm_unit("sd_cca_certified_copay", period)
        active_certification = enrolled & ~at_redetermination & (certified_copay >= 0)
        copay = where(active_certification, min_(copay, certified_copay), copay)
        # TANF enrollment waives the family co-payment. Foster and protective-
        # services waivers are child-specific: the family amount remains when
        # any ordinary eligible child is covered, and is zero only when all
        # eligible covered children qualify for a child-based waiver.
        is_tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        person = spm_unit.members
        is_eligible_child = person("sd_cca_eligible_child", period)
        receives_child_based_waiver = person("is_in_foster_care", period) | person(
            "receives_or_needs_protective_services", period.this_year
        )
        waived_child = is_eligible_child & receives_child_based_waiver
        ordinary_child = is_eligible_child & ~receives_child_based_waiver
        # The state plan in force from October 2024 waives the fee for these
        # children, and BEES 9.2 divides it among the children in care. So an
        # ordinary child without care doesn't owe it beside a waived child
        # who is in care. Any entered hours, days or bill of the child's own,
        # care after school included, or an entered share of the family's bill
        # shows care. So does a fee that the state has already assigned.
        if period.start >= (2024, 10, 1):
            year = period.this_year
            hours = person("childcare_hours_per_week", year)
            in_care = (
                (hours > 0)
                | (person("childcare_days_per_week", year) > 0)
                | (person("childcare_hours_per_day", year) > 0)
                | (person("childcare_attending_days_per_month", year) > 0)
                | (person("after_school_expenses", year) > 0)
                | spm_unit.project(active_certification & (certified_copay > 0))
            )
            # Without an entered bill the model splits the family's bill among
            # all its children, so a calculated share doesn't show care.
            if has_input_for_period(
                person.simulation, "pre_subsidy_childcare_expenses", year
            ):
                in_care = in_care | (person("pre_subsidy_childcare_expenses", year) > 0)
            # An entered share does: it says whose care the family's bill pays for.
            if has_input_for_period(person.simulation, "shares_childcare_bill", year):
                in_care = in_care | person("shares_childcare_bill", year)
            waived_care = spm_unit.project(spm_unit.any(waived_child & (hours > 0)))
            ordinary_child = ordinary_child & (in_care | ~waived_care)
        child_based_waiver = spm_unit.any(waived_child) & ~spm_unit.any(ordinary_child)
        waived = is_tanf_enrolled | child_based_waiver
        return where(waived, 0, copay)
