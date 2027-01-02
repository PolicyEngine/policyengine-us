from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dese.ccs.mo_ccs_maximum_daily_benefit import (
    short_visit,
)
from policyengine_us.variables.gov.states.mo.dese.ccs.income.mo_ccs_adjusted_income import (
    chart_income,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.mo.dese.ccs.copay.mo_ccs_assigned_fee_tier import (
    latest_assigned_fee_tier,
)
from policyengine_us.variables.gov.states.mo.dese.ccs.mo_ccs_time_category import (
    MOCCSTimeCategory,
)


MAX_CHART_SIZE = 20


def raw_fee_tier(spm_unit, period, parameters, size):
    """Read the dated chart before applying fee assignments or exemptions."""
    charts = parameters(period).gov.states.mo.dese.ccs.copay.tier
    adjusted = spm_unit("mo_ccs_adjusted_income", period)
    gross = spm_unit("mo_ccs_countable_income", period)
    largest = charts.size_20.calc(adjusted)
    if period.start < (2025, 10, 1):
        return select(
            [size == n for n in range(1, MAX_CHART_SIZE)],
            [
                getattr(charts, f"size_{n}").calc(adjusted)
                for n in range(1, MAX_CHART_SIZE)
            ],
            default=largest,
        ), gross

    cents, monthly_gross = chart_income(spm_unit, period, parameters)
    tier = largest
    for n in range(1, MAX_CHART_SIZE + 1):
        chart = getattr(charts, f"size_{n}")
        # The next threshold is the inclusive monthly top plus 0.0001.
        tops = np.rint(np.array(chart.thresholds[1:]) * 100) * MONTHS_IN_YEAR
        index = np.searchsorted(tops, cents, side="left")
        tier = where(size == n, np.asarray(chart.amounts)[index], tier)
    supported = (size >= 1) & (size <= MAX_CHART_SIZE)
    return tier, where(supported, monthly_gross, gross)


class mo_ccs_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Missouri Child Care Subsidy monthly sliding fee"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        # PDF pages 64–66
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/07/Missouri%20FFY%202022-2024%20CCDF%20Plan%20Amendment%202.pdf#page=64",
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/10/10.2025%20Income%20Eligibility%20Table%20%282%29.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mo.dese.ccs.copay
        person = spm_unit.members
        is_eligible_child = person("mo_ccs_eligible_child", period)
        is_special_needs = person("mo_ccs_special_needs", period)
        # Family waivers include children who cannot receive a payment, as
        # well as eligible 18-year-olds covered by the extended age limit.
        family_child = person("is_child", period.this_year) | is_eligible_child
        protective_child = family_child & person("mo_ccs_protective_services", period)
        homeless = spm_unit.household("is_homeless", period.this_year)
        waiver = p.family_fee_waiver
        waives_fee = (
            waiver.all_families
            | (
                waiver.protective_services_or_homelessness
                & (homeless | spm_unit.any(protective_child))
            )
            | (waiver.special_needs & spm_unit.any(family_child & is_special_needs))
        )

        size = spm_unit("spm_unit_size", period.this_year)
        tier, gross_income = raw_fee_tier(spm_unit, period, parameters, size)

        # Tier zero is the chart's annual minimum. The gross-income tests
        # also assign that tier. Countable income excludes Temporary Assistance.
        tanf_only = spm_unit("is_tanf_enrolled", period) & (gross_income == 0)
        state = spm_unit.household("state_code_str", period.this_year)
        # Use the SMI in effect this month. The chart's SMI row uses annual
        # amounts rounded to whole dollars before applying the percentage.
        annual_smi = np.round(smi(size, state, period, parameters))
        # Compare monthly amounts at the same precision so equality pays the daily fee.
        smi_floor = (annual_smi * p.smi_minimum_rate / MONTHS_IN_YEAR).astype(
            gross_income.dtype
        )
        tier = where(tanf_only | (gross_income < smi_floor), 0, tier)

        # A continuing award keeps its assigned tier across chart and SMI
        # updates. Without an assignment, model a determination this month.
        assigned_tier = latest_assigned_fee_tier(spm_unit, period)
        continuing = spm_unit("mo_ccs_enrolled", period) & (assigned_tier >= 0)
        tier = where(continuing, assigned_tier, tier)

        # The daily fee per child depends on the tier and the child's care
        # time unit (full, half, or part).
        time_category = person("mo_ccs_time_category", period)
        full_fee = p.daily_fee.full_unit.calc(tier)
        half_fee = p.daily_fee.half_unit.calc(tier)
        part_fee = p.daily_fee.part_unit.calc(tier)
        # tier is an SPMUnit-level array; broadcast to people via their unit.
        daily_fee = select(
            [
                time_category == MOCCSTimeCategory.FULL_TIME,
                time_category == MOCCSTimeCategory.HALF_TIME,
                time_category == MOCCSTimeCategory.PART_TIME,
            ],
            [
                spm_unit.project(full_fee),
                spm_unit.project(half_fee),
                spm_unit.project(part_fee),
            ],
        )

        # Children with special needs were individually exempt even before
        # the family waiver (5 CSR 25-200.060(3)(C)4).
        days = person("childcare_attending_days_per_month", period.this_year)
        pays_sliding_fee = (
            is_eligible_child
            & ~is_special_needs
            & (days > 0)
            & ~short_visit(person, period, parameters)
        )
        monthly_fee = spm_unit.sum(daily_fee * days * pays_sliding_fee)

        # Both fees require at least one nonexempt child in care.
        owes_fee = spm_unit.any(pays_sliding_fee) & ~waives_fee
        minimum_fee = p.minimum_annual_fee / MONTHS_IN_YEAR
        return where(owes_fee, where(tier == 0, minimum_fee, monthly_fee), 0)
