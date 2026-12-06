from policyengine_us.model_api import *


class wa_wccc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0023",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0075",
        "https://lawfilesext.leg.wa.gov/law/wsr/2022/05/22-05-007.htm",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
    )

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("wa_wccc_countable_income", period)
        income_limit = spm_unit("wa_wccc_smi_limit", period)
        # RCW 43.216.802(5) also extends income eligibility to households
        # receiving SNAP, but WA's 60-65% SMI limit already exceeds SNAP's
        # 130% FPL gross income test for typical household sizes, so the
        # SNAP categorical branch is not modeled at the moment.
        return countable_income <= income_limit

    def formula_2022_03_06(spm_unit, period, parameters):
        # Compare monthly amounts at cent precision to preserve equality.
        countable_income = spm_unit("wa_wccc_countable_income", period)
        income_limit = spm_unit("wa_wccc_smi_limit", period)
        rounded_income = round_(countable_income.astype(np.float64), 2)
        rounded_limit = round_(income_limit.astype(np.float64), 2)

        p = parameters(period).gov.states.wa.dcyf.wccc.eligibility.income
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        uses_homeless_rate = p.homeless_smi_limit_applies & is_homeless
        person = spm_unit.members
        is_parent = person("is_tax_unit_head_or_spouse", period.this_year)
        is_in_school = person("is_in_k12_school", period.this_year)
        has_high_school_parent = spm_unit.any(is_parent & is_in_school)

        # WAC 110-15-0023(2)(b) sets a strict homeless grace period limit.
        # RCW 43.216.814(3)(a)(ii) sets an inclusive high-school parent limit.
        return where(
            uses_homeless_rate & ~has_high_school_parent,
            rounded_income < rounded_limit,
            rounded_income <= rounded_limit,
        )
