from policyengine_us.model_api import *


def ky_liheap_points_amount(spm_unit, period, parameters, fuel_points, fpg):
    """Return the point-based subsidy for the supplied fuel points.

    Heating and the electric cooling subsidy share the household-size,
    income-band and housing points. fpg is the annual guideline that sets the
    income bands.
    """
    p = parameters(period).gov.states.ky.dcbs.liheap.payment
    income = spm_unit("ky_liheap_income", period) / MONTHS_IN_YEAR
    monthly_fpg = fpg / MONTHS_IN_YEAR
    size = spm_unit("spm_unit_size", period)
    # 921 KAR 4:116 Section 4(1)(e) lowers benefits for federally assisted
    # housing or receipt of a utility allowance. A household receiving a
    # utility allowance is already an assisted household.
    subsidized = spm_unit("receives_housing_assistance", period) | spm_unit.household(
        "is_in_public_housing", period
    )
    band = 0
    for rate in p.income_bands:
        band = band + (income > np.ceil(monthly_fpg * rate))
    # The FY2025 and FY2026 workbooks reverse the income bands in their
    # assisted housing formulas. That conflicts with 921 KAR 4:116 Section
    # 4(1)(c). Both schedules give the lowest band the most points before
    # the assisted housing reduction under Section 4(1)(e).
    income_points = where(
        subsidized,
        p.income_points.subsidized.calc(band),
        p.income_points.unsubsidized.calc(band),
    )
    points = min_(size, p.maximum_household_points) + income_points + fuel_points
    amount = np.ceil(points * p.dollars_per_point)
    return where(subsidized, np.ceil(amount * p.subsidized_housing_rate), amount)


class ky_liheap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Kentucky LIHEAP regular heating assistance"
    documentation = (
        "Verified for FY2025 and FY2026. Earlier years use model parameter "
        "backfilling and are unverified historical estimates."
    )
    defined_for = "ky_liheap_eligible"
    reference = (
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/KY_BenefitMatrix_Heat-Cool_2026.xlsx",
        "https://liheapch.acf.gov/docs/2025/benefits-matricies/KY_BenefitMatrix_2025.xlsx",
        # Sections 2.4-2.6 (pages 8-9).
        "https://liheapch.acf.gov/docs/2026/state-plans/KY_Plan_2026.pdf#page=8",
        # Section 4(1).
        "https://apps.legislature.ky.gov/law/kar/titles/921/004/116/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.liheap.payment
        size = spm_unit("spm_unit_size", period)
        fuel = spm_unit("heating_type", period)
        types = fuel.possible_values
        fuel_points = p.fuel_points[fuel]
        coal_adjustment = (fuel == types.COAL) * p.coal_adjustment.calc(size)
        # Both workbooks apply the two-person coal adjustment. The FY2026
        # "rev benefit income range" sheet uses the 2025 guidelines despite
        # its title and matches the plan's $15-$250 range. We exclude the
        # conditional "if no funding FFY26" sheet.
        amount = ky_liheap_points_amount(
            spm_unit,
            period,
            parameters,
            fuel_points + coal_adjustment,
            spm_unit("ky_liheap_fpg", period),
        )
        # Fuels without a published column (OTHER, SOLAR, UNSPECIFIED, NONE)
        # carry zero points, which also marks them as having no schedule. The
        # full seasonal subsidy may credit the account, so it is not capped at
        # the current bill.
        return where(fuel_points > 0, amount, 0)
