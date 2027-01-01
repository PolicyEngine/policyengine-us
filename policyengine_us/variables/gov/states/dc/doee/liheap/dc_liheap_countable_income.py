from policyengine_us.model_api import *


class dc_liheap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "DC LIHEAP countable income"
    documentation = (
        "Annual gross household income counted for the District of Columbia "
        "LIHEAP. Each counted source maps to a row ticked in the state plan's "
        "countable income checklist. Wages count before deductions, and each "
        "net business, rental and other source is floored at zero. Earnings "
        "of members under 18 are excluded. From FY2026 Social Security counts "
        "net of the Medicare Part B premium. District cash assistance (TANF, POWER, "
        "General Assistance for Children and the Optional State "
        "Supplementary Payment) counts as income. Insurance payments, gifts, "
        "lump sums and capital gains are not counted. Supply this amount "
        "directly when the detailed program amount is known."
    )
    reference = (
        # Section 1.9, Social Security row.
        "https://liheapch.acf.gov/docs/2025/state-plans/DC_Plan_2025.pdf#page=6",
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
        social_security = max_(person("social_security", period), 0)
        # From FY2026 section 1.9 ticks "Excluding MediCare deduction" for
        # Social Security, so each person's benefit counts net of the Part B
        # premium that person pays. The FY2025 plan ticks "Including MediCare
        # deduction". medicare_part_b_premium is zero for a person not
        # enrolled and excludes any share a Medicare Savings Program pays.
        if p.social_security_net_of_medicare_premium:
            premium = person("medicare_part_b_premium", period)
            social_security = max_(social_security - premium, 0)
        personal_income = where(adult, earned, 0) + unearned + social_security
        # Section 1.9 ticks TANF and General Assistance benefits, which cover
        # TANF and General Assistance for Children. No District LIHEAP source
        # names POWER or the Optional State Supplementary Payment to SSI; they
        # count as cash assistance under the gross income basis of section
        # 1.8. SPM-unit payments are added once, and the person-level
        # supplement is summed over members.
        assistance = add(spm_unit, period, ["tanf", "dc_power", "dc_gac", "dc_ossp"])
        return spm_unit.sum(personal_income) + assistance
