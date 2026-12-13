from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction_occupation_requirement_met import (
    is_sstb_for_tip_income_deduction,
)


class ga_cash_tip_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia cash tip exclusion"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    # GA HB463 Section 2-4 adds O.C.G.A. § 48-7-27(a)(17).
    reference = (
        # PDF pages 7-8
        "https://www.legis.ga.gov/api/legislation/document/20252026/249080#page=7"
    )

    def formula(tax_unit, period, parameters):
        # GA HB463 § 48-7-27(a)(17) (TY 2026-2028): each employee in a
        # customarily-tipped occupation may exclude up to $1,750 of cash
        # tips from Georgia taxable income.
        #
        # The bill defines "cash tips" to include cash plus charged tips
        # received voluntarily (but excludes mandatory service charges
        # where consequence-in-nonpayment, subject-to-negotiation, or
        # determined-by-payor fails). We approximate this with the generic
        # `tip_income` variable, which does not distinguish among cash,
        # charged, and mandatory categories. Reasonable approximation in
        # practice, since `tip_income` typically reflects voluntary tips.
        #
        # § 48-7-27(a)(17)(D)(ii) requires a Treasury code and bars
        # "Occupations excluded under Section 63 of the Internal Revenue Code".
        # IRC § 63(b)(5) points to § 224, so we use its SSTB exclusion as
        # a proxy. The IRS enforcement transition does not change the Code
        # that Georgia references.
        #
        # § 48-7-27(a) subtracts the exclusion from the taxpayer's federal
        # adjusted gross income. A dependent's tips are the dependent's own
        # income (26 U.S.C. 73(a) for a child's services), left out of the
        # filer's federal AGI (see irs_gross_income), so they never count.
        person = tax_unit.members
        tip_income = person("tip_income", period)
        occupation_eligible = person(
            "tip_income_deduction_occupation_requirement_met", period
        ) & ~is_sstb_for_tip_income_deduction(person, period)
        not_dependent = ~person("is_tax_unit_dependent", period)
        qualified_tips = tip_income * occupation_eligible * not_dependent
        cap = parameters(period).gov.states.ga.tax.income.agi.exclusions.tips.cap
        return tax_unit.sum(min_(qualified_tips, cap))
