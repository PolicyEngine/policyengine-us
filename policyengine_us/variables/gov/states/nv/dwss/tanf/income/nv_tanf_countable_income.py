from policyengine_us.model_api import *


class nv_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 21, 23, 25-26
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=21",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-c_180.pdf#page=2",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["nv_tanf_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2020_12_31(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.income
        person = spm_unit.members
        eligible_child = (
            person("is_child", period.this_year)
            & person("is_tax_unit_dependent", period.this_year)
            & (
                (person("monthly_age", period) < p.childcare_age_limit)
                | person("is_disabled", period.this_year)
            )
        )
        # Reported out-of-pocket expenses represent verified care needed for work.
        childcare = where(
            spm_unit.any(eligible_child),
            max_(spm_unit("childcare_expenses", period), 0),
            0,
        )
        earnings = spm_unit("nv_tanf_countable_earned_income", period)
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        return max_(earnings - childcare, 0) + unearned
