from policyengine_us.model_api import *


class ct_c4k(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible"
    label = "Connecticut Care 4 Kids subsidy amount"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/care-4-kids-regulations/#rates",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        weekly_rate = person("ct_c4k_payment_rate", period)
        eligible_child = person("ct_c4k_eligible_child", period)
        monthly_rate = where(
            eligible_child, weekly_rate * WEEKS_IN_YEAR / MONTHS_IN_YEAR, 0
        )

        expense_variable = "pre_subsidy_childcare_expenses"
        child_charges = max_(person(expense_variable, period), 0)
        child_capped_cost = spm_unit.sum(min_(monthly_rate, child_charges))

        has_itemized_charges = has_input_for_period(
            spm_unit.simulation, expense_variable, period.this_year
        ) & spm_unit.any(child_charges > 0)

        # With only a family total, allocate an equal share to each child.
        # Allow only the eligible children's shares toward the family cap.
        is_child = person("is_child", period.this_year) | eligible_child
        child_count = spm_unit.sum(is_child)
        ineligible_count = spm_unit.sum(is_child & ~eligible_child)
        eligible_share = 1 - ineligible_count / max_(child_count, 1)
        total_charges = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        family_capped_cost = min_(
            spm_unit.sum(monthly_rate), total_charges * eligible_share
        )
        capped_cost = where(has_itemized_charges, child_capped_cost, family_capped_cost)

        family_fee = spm_unit("ct_c4k_family_fee", period)
        return max_(capped_cost - family_fee, 0)
