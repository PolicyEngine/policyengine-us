from policyengine_us.model_api import *


class il_liheap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Illinois LIHEAP countable income"
    documentation = (
        "Annual gross household income counted for Illinois LIHEAP under 47 "
        "Ill. Adm. Code 100.30: gross income of all household members, less "
        "the income types the rule lists as not income. Annual amounts stand "
        "for twelve times the rule's 30-day income. Wages count before "
        "deductions, and each net business, rental and other source is "
        "floored at zero. Earnings of dependent members under 18 are excluded. "
        "Where the rule names no income type, the state plan and the DCEO "
        "procedures manual decide: Social Security and Railroad Retirement "
        "count net of the Medicare Part B premium, child support is not "
        "counted and gambling winnings count. TANF and Aid to the Aged, Blind "
        "or Disabled count as income. "
        "Gifts and capital gains are not counted. "
        "Supply this amount directly when the detailed program amount is "
        "known."
    )
    reference = (
        "https://www.ilga.gov/ftp/JCAR/AdminCode/047/047001000A00300R.html",
        # Sections 1.8-1.9, PDF pages 6-7.
        "https://liheapch.acf.gov/docs/2026/state-plans/IL_Plan_2026.pdf#page=6",
        # Sections 1.8-1.9, PDF pages 6-7.
        "https://liheapch.acf.gov/docs/2027/state-plans/IL_Plan_2027.pdf#page=6",
        # PDF pages 56, 60-65, 74-75, 85
        "https://www.iacaanet.org/wp-content/uploads/2025/02/2025-Energy-Assistance-Procedures-Manual-with-Resource-Docs-and-Forms.pdf#page=56",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dceo.liheap.income
        person = spm_unit.members
        earned = 0
        for source in p.sources.earned:
            earned = earned + max_(person(source, period), 0)
        # 47 Ill. Adm. Code 100.30 excludes "Earned income of dependent
        # minors (children under 18)". Tax dependency approximates dependency.
        dependent_minor = (person("age", period) < p.earned_income_min_age) & person(
            "is_tax_unit_dependent", period
        )
        unearned = 0
        for source in p.sources.unearned:
            unearned = unearned + max_(person(source, period), 0)
        # The rule names no Medicare premium. Plan section 1.9 ticks
        # "Excluding MediCare deduction", and the DCEO procedures manual has
        # staff subtract the Medicare amount withheld from Social Security and
        # from Railroad Retirement. medicare_part_b_premium is zero for a
        # person not enrolled and excludes any share a Medicare Savings
        # Program pays. The premium comes out once, from the two together.
        benefits = 0
        for source in p.sources.net_of_medicare_premium:
            benefits = benefits + max_(person(source, period), 0)
        premium = person("medicare_part_b_premium", period)
        net_benefits = max_(benefits - premium, 0)
        personal_income = where(dependent_minor, 0, earned) + unearned + net_benefits
        # TANF and Aid to the Aged, Blind or Disabled are gross income that
        # the rule's list does not name, and plan section 1.9 ticks TANF and
        # General Assistance benefits. Each grant is added once per SPM unit.
        assistance = add(spm_unit, period, ["tanf", "il_aabd"])
        return spm_unit.sum(personal_income) + assistance
