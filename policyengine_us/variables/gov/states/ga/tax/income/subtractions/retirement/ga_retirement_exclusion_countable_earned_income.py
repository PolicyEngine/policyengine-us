from policyengine_us.model_api import *


class ga_retirement_exclusion_countable_earned_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Countable earned income for the Georgia retirement exclusion for each person"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.georgia.gov/document/booklet/2021-it-511-individual-income-tax-booklet/download",  # Page 15
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download",  # Page 15
        # O.C.G.A. § 48-7-27(a)(5)(E)(i), as amended by HB 1437 (2022)
        # Section 2-3.
        "https://www.legis.ga.gov/api/legislation/document/20212022/212122#page=8",
        # Ga. Comp. R. & Regs. 560-7-4-.02(4)(b)1.
        "https://rules.sos.ga.gov/gac/560-7-4-.02",
        # 2025 IT-511, Retirement Income Exclusion.
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=24",
        # 2026 IT-511, Schedule 1, Page 2, Lines 1-5.
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=50",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.agi.exclusions.retirement.cap
        # O.C.G.A. § 48-7-27(a)(5)(E)(i) counts net business income as earned
        # income. Ga. Comp. R. & Regs. 560-7-4-.02(4)(b)1 counts partnership
        # income as earned only when it is subject to self-employment tax;
        # the rest is unearned (ga_retirement_exclusion_countable_partnership_income).
        # The rule counts S corporation income as earned when the taxpayer or
        # spouse materially participates (IRC 469); the rest is unearned
        # (ga_retirement_exclusion_countable_s_corp_income). A combined
        # partnership and S corporation amount entered without its parts
        # counts as S corporation income.
        partnership_s_corp_income = person("partnership_s_corp_income", period)
        partnership_income = person("partnership_income", period)
        s_corp_income = partnership_s_corp_income - partnership_income
        unearned_s_corp_income = person(
            "ga_retirement_exclusion_countable_s_corp_income", period
        )
        earned_income = (
            person("earned_income", period)
            + person("partnership_self_employment_net_earnings", period)
            + s_corp_income
            - unearned_s_corp_income
        )
        return min_(p.earned_income, earned_income)
