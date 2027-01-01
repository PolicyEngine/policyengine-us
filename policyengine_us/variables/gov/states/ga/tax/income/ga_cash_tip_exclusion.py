from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction_occupation_requirement_met import (
    is_sstb_for_tip_income_deduction,
    only_business_is_losing_service,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ga_cash_tip_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia cash tip exclusion"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    end = "2028-12-31"  # O.C.G.A. § 48-7-27(a)(17)(E).
    # GA HB463 Section 2-4 adds O.C.G.A. § 48-7-27(a)(17).
    reference = (
        # PDF pages 7-8
        "https://www.legis.ga.gov/api/legislation/document/20252026/249080#page=7"
    )

    def formula_2026(tax_unit, period, parameters):
        # GA HB463 § 48-7-27(a)(17) (TY 2026-2028): each individual in a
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
        code = person("treasury_tipped_occupation_code", period)
        codes = parameters(period).gov.irs.deductions.tip_income.listed_occupation_codes
        # A caller may report occupation eligibility instead of a code. An
        # entered false leaves out that person's tips under a listed code too.
        requirement = "tip_income_deduction_occupation_requirement_met"
        met = person(requirement, period)
        listed = where(
            code == 0,
            met,
            np.isin(code, codes) & (met | ~reported(person, requirement, period)),
        )
        # (17)(D)(i) covers customer tips from both jobs and businesses.
        # Only the tip-sharing clause is limited to employees.
        business = person("self_employment_tip_income", period)
        # This amount leaves out tips from a specified service business.
        qualified = max_(0, person("reported_qualified_business_tips", period))
        business_tips = min_(tip_income, where(business < 0, qualified, business))
        employee = tip_income - business_tips
        own_service = is_sstb_for_tip_income_deduction(person, period)
        employee = where((business < 0) & own_service, 0, employee)
        # As for federal tips, an amount overrides the all-employers flag.
        amount = person("sstb_employer_tip_income", period)
        # Without a split, the employer flag cannot tell us how much an
        # ordinary business paid. Keep all tips regardless of wages until
        # the worker reports the split or the excluded employer amount.
        ordinary_business = (
            (person("self_employment_income", period) != 0)
            | (person("farm_operations_income", period) != 0)
            | (person("partnership_income", period) != 0)
            | (person("s_corp_income", period) != 0)
            | (person("partnership_s_corp_income", period) != 0)
            | (person("partnership_self_employment_net_earnings", period) != 0)
            | (person("reported_qualified_business_tips", period) > 0)
            | (
                person("is_self_employed", period)
                & (person("sstb_self_employment_income", period) == 0)
            )
        )
        unknown_split = (business < 0) & ~own_service & ordinary_business
        excluded = person("tipped_employer_is_sstb", period) & ~unknown_split
        job_tips = where(amount >= 0, max_(0, employee - amount), employee * ~excluded)
        # Georgia imposes no net income limit on ordinary business tips.
        # If both businesses lost money, the entries cannot identify which
        # paid the tips. Keep them unless the loss is solely from service.
        service = own_service | only_business_is_losing_service(person, period)
        eligible = job_tips + where(
            service, min_(business_tips, qualified), business_tips
        )
        not_dependent = ~person("is_tax_unit_dependent", period)
        qualified_tips = eligible * listed * not_dependent
        cap = parameters(period).gov.states.ga.tax.income.agi.exclusions.tips.cap
        return tax_unit.sum(min_(qualified_tips, cap))
