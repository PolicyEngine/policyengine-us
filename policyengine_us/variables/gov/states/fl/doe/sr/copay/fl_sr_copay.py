from policyengine_us.model_api import *


class fl_sr_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Florida School Readiness family copay"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.elclc.org/wp-content/uploads/2025/10/2025-2026-Sliding-Fee-Schedule-for-10012025-4-and-6-Percent.pdf#page=1",
        "https://www.elcduval.org/wp-content/uploads/2025/07/Rule-6M-4.400_Frequently-Asked-Questions.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.doe.sr.copay
        # Floor income at zero so a self-employment loss cannot produce a
        # negative copay (which would otherwise inflate the benefit above
        # actual childcare expenses).
        countable_income = max_(spm_unit("fl_sr_countable_income", period), 0)
        # The schedule lists whole dollars of annual income. A row ends at its
        # share of the whole-dollar SMI, to the nearest dollar, and the next row
        # starts a dollar higher. Whole-dollar income is therefore in the row
        # when it is no more than half a dollar above the share.
        annual_income = np.floor(np.round(countable_income * MONTHS_IN_YEAR, 2))
        annual_smi = np.round(spm_unit("fl_sr_smi", period) * MONTHS_IN_YEAR)
        smi_ratio = where(annual_smi > 0, (annual_income - 0.5) / annual_smi, 0)

        # One copay per household (6M-4.400 FAQ Q7/Q8). Full-time copay
        # percentages apply when any eligible child has full-time authorized
        # care; otherwise the part-time percentages apply.
        person = spm_unit.members
        is_eligible_child = person("is_fl_sr_child_eligible", period)
        time_category = person("fl_sr_time_category", period)
        is_full_time = time_category == time_category.possible_values.FULL_TIME
        hours = person("childcare_hours_per_day", period.this_year)
        care_days = person("childcare_attending_days_per_month", period.this_year)
        in_care = is_eligible_child & ((hours > 0) | (care_days > 0))
        # A sibling outside care must not trigger the full-time fallback fee.
        any_full_time = spm_unit.any(in_care & is_full_time)

        copay_rate = where(
            any_full_time,
            p.smi_scale.full_time_rate.calc(smi_ratio, right=True),
            p.smi_scale.part_time_rate.calc(smi_ratio, right=True),
        )
        copay = countable_income * copay_rate
        # The copay may not exceed 7% of family income (45 CFR 98.45(l)(3)).
        capped_copay = min_(copay, countable_income * p.max_share_of_income)
        # Waive the copay for the families listed in State Plan s. 3.3.1
        # (<=150% FPL, homeless, child with a disability, Head Start, foster care).
        waived = spm_unit("fl_sr_copay_waived", period)
        return where(waived | ~spm_unit.any(in_care), 0, capped_copay)
