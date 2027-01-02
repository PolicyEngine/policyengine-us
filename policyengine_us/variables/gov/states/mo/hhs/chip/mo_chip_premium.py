from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class mo_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri MO HealthNet for Kids monthly CHIP premium"
    unit = USD
    documentation = (
        "Monthly Missouri MO HealthNet for Kids (separate CHIP) premium "
        "paid by the tax unit. The state sets one household-level monthly "
        "premium that varies by both family size and three FPL tiers, "
        "assigned by comparing monthly income to the Appendix E chart's "
        "dollar boundaries: each FPL percentage converted to monthly "
        "dollars and rounded up to the next whole dollar. Defined monthly "
        "because Missouri revises the Appendix E schedule every July 1, so "
        "a calendar year spans two schedules. "
        "American Indian and Alaska Native children owe no premium under "
        "42 CFR 457.535."
    )
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://mydss.mo.gov/childrens-health-insurance-program-chip-premium-chart",
        "https://dssmanuals.mo.gov/wp-content/uploads/2019/05/appendix-e.pdf",
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.640",
        # PDF pages 2, 70
        "https://www.medicaid.gov/CHIP/Downloads/MO/MO-15-0009.pdf#page=2",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        # Every input below is annually defined: eligibility and the pregnancy
        # count are counts, and the income level is a ratio, so none of them
        # should be divided into a monthly value.
        year = period.this_year
        # Only CHIP children trigger the premium (RSMo 208.640.1). Show-Me
        # Healthy Babies pregnant women and unborn children pay no premiums
        # or cost sharing (MO-15-0009 approval letter and section 8.2.4).
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children. The family still owes its one premium for any other child.
        person = tax_unit.members
        charged_child = person("is_chip_eligible_child", year) & ~person(
            "is_american_indian_or_alaska_native_for_chip", year
        )
        has_chip_child = tax_unit.any(charged_child)
        income_level = tax_unit("tax_unit_medicaid_income_level", year)
        family_size = tax_unit("tax_unit_size", year)
        pregnant_count = add(tax_unit, year, ["current_pregnancies"])
        state_group = tax_unit.household("state_group_str", year)
        # The FPG parameters are annual dollars, and parameters are never
        # auto-divided, so both FPG figures below are converted to monthly
        # dollars explicitly.
        # tax_unit_medicaid_income_level divides income by an FPG that
        # counts children a pregnant member is expected to deliver;
        # multiply by that same FPG to recover monthly dollar income. Read it
        # at the year so it resolves at the same instant as the annual income
        # level's divisor and the round-trip cancels exactly.
        income_fpg = fpg(family_size + pregnant_count, state_group, year, parameters)
        # Missouri keys the Appendix E chart on the CHIP child's MAGI
        # household size, which counts a pregnant member as one person -
        # the unborn child counts only in the pregnant member's own
        # household (DSS manual 1885.010.00 household example).
        # Each July edition of the chart derives its dollar boundaries from
        # its issue year's January FPG and stays in force through the
        # following June (the 07-25 chart's size-2 tier 1 floor is 1.5 x the
        # 2025 FPG, and the 07-26 chart's is 1.5 x the 2026 FPG), so
        # January-June months read the prior January's FPG.
        if period.start.month >= 7:
            chart_instant = f"{period.start.year}-01-01"
        else:
            chart_instant = f"{period.start.year - 1}-01-01"
        monthly_fpg = (
            fpg(family_size, state_group, chart_instant, parameters) / MONTHS_IN_YEAR
        )
        p = parameters(period).gov.states.mo.hhs.chip.premium
        # The Appendix E chart sets each tier boundary at the FPL percentage
        # converted to monthly dollars and rounded up to the next whole
        # dollar; income at the published boundary falls in the lower tier,
        # and the tier 1 floor itself is charged the tier 1 premium.
        # Products are rounded to cents before the ceiling to avoid float
        # error tipping exact whole-dollar boundaries upward.
        tier_1_floor = np.ceil(np.round(monthly_fpg * p.fpl_floor.tier_1, 2))
        tier_2_floor = np.ceil(np.round(monthly_fpg * p.fpl_floor.tier_2, 2))
        tier_3_floor = np.ceil(np.round(monthly_fpg * p.fpl_floor.tier_3, 2))
        monthly_income = np.round(income_level * income_fpg / MONTHS_IN_YEAR, 2)
        # Appendix E charges one household premium. Only CHIP children who
        # may be charged supply the household amount. Use the highest reported
        # band if they differ, and the annual average if none reports.
        reported = person("medicaid_current_monthly_household_income", year)
        household_report = tax_unit.max(where(charged_child, reported, -1))
        monthly_income = where(household_report >= 0, household_report, monthly_income)
        monthly_premium = select(
            [
                monthly_income > tier_3_floor,
                monthly_income > tier_2_floor,
                monthly_income >= tier_1_floor,
            ],
            [
                p.tier_3.calc(family_size),
                p.tier_2.calc(family_size),
                p.tier_1.calc(family_size),
            ],
            default=0,
        )
        return has_chip_child * monthly_premium
