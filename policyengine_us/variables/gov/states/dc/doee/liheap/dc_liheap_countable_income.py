from policyengine_us.model_api import *


class dc_liheap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "DC LIHEAP countable income"
    documentation = (
        "Annual gross household income counted for the District of Columbia "
        "LIHEAP. The state plan's countable income checklist is the only "
        "published list of income types, so each counted source maps to a "
        "ticked row. Wages count before deductions, and each net business, "
        "rental and other source is floored at zero. Earnings of members "
        "under 18 are excluded. Social Security counts net of the Medicare "
        "Part B premium. District cash assistance (TANF, POWER, General "
        "Assistance for Children and the Optional State Supplementary "
        "Payment) counts as income. Insurance payments, gifts, lump sums and "
        "capital gains are not counted. Supply this amount directly when the "
        "detailed program amount is known."
    )
    reference = (
        # Sections 1.8-1.9, PDF pages 5-7.
        "https://liheapch.acf.gov/docs/2026/state-plans/DC_Plan_2026.pdf#page=5",
        # Sections 1.8-1.9, PDF pages 5-7.
        "https://liheapch.acf.gov/docs/2027/state-plans/DC_Plan_2027.pdf#page=5",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.doee.liheap.income
        person = spm_unit.members
        earned = 0
        for source in p.sources.earned:
            earned = earned + max_(person(source, period), 0)
        # Section 1.9 leaves "Earned income of a child under the age of 18"
        # empty.
        adult = person("age", period) >= p.earned_income_min_age
        unearned = 0
        for source in p.sources.unearned:
            unearned = unearned + max_(person(source, period), 0)
        # Section 1.9 ticks "Excluding MediCare deduction" for Social Security,
        # so each person's benefit counts net of the Part B premium that
        # person pays. medicare_part_b_premium is zero for a person not
        # enrolled and excludes any share a Medicare Savings Program pays.
        social_security = max_(person("social_security", period), 0)
        premium = person("medicare_part_b_premium", period)
        net_social_security = max_(social_security - premium, 0)
        personal_income = where(adult, earned, 0) + unearned + net_social_security
        # Section 1.9 ticks TANF and General Assistance benefits, which cover
        # TANF and General Assistance for Children. No District LIHEAP source
        # names POWER or the Optional State Supplementary Payment to SSI; they
        # count as cash assistance under the gross income basis of section
        # 1.8. SPM-unit payments are added once, and the person-level
        # supplement is summed over members.
        assistance = add(spm_unit, period, ["tanf", "dc_power", "dc_gac", "dc_ossp"])
        return spm_unit.sum(personal_income) + max_(assistance, 0)
