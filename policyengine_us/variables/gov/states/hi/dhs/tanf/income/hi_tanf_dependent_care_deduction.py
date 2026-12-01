from policyengine_us.model_api import *


class hi_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31",
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=20",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.deductions.dependent_care

        # Per HAR 17-676-54.1(c)(4) and (d)(4) and the HAR 17-676-2
        # definition, the deduction covers only the cost of care for each
        # incapacitated adult in the household (State Plan 10.2.2: "cost of
        # care for a disabled adult household member"). Child care is not
        # deducted.
        person = spm_unit.members
        is_adult = ~person("is_child", period.this_year)
        is_disabled_adult = is_adult & person("is_disabled", period.this_year)
        adult_care_expenses = person("care_expenses", period) * is_disabled_adult

        # Determine rate based on MAX of adult hours
        # If either parent works full-time, use full-time rate
        hours = person("weekly_hours_worked_before_lsr", period.this_year)
        # Only consider adult hours (children get 0)
        adult_hours = where(is_adult, hours, 0)
        max_adult_hours = spm_unit.max(adult_hours)

        # Full-time = 32+ hours/week
        # Rate is $175 (full-time) or $165 (part-time) per person
        rate = p.amount.calc(max_adult_hours)

        # Deduct each disabled adult's actual cost up to the rate
        return spm_unit.sum(np.floor(min_(adult_care_expenses, spm_unit.project(rate))))
