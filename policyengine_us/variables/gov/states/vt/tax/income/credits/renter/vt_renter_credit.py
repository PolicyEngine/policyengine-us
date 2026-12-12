from functools import lru_cache

from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.fmr import fair_market_rents, nearest_fmr_year
from policyengine_us.parameters.gov.hud.income_limits import (
    available_income_limit_years,
    lookup_income_limit,
)
from policyengine_us.tools.geography.county_helpers import (
    county_key_for_lookup,
    load_county_fips_dataset,
    map_county_string_to_enum,
)
from policyengine_us.variables.gov.hud.hud_fair_market_rent import (
    EXTRA_BEDROOM_FMR_INCREMENT,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


@lru_cache
def _hud_renter_credit_bases(year):
    counties = load_county_fips_dataset().query("state == 'VT'")
    county_fips = counties["county_fips"]
    county_indices = map_county_string_to_enum(
        counties["county_name"], counties["state"]
    )
    county_keys = pd.Index(np.asarray(County._member_names_)[county_indices])
    very_low = lookup_income_limit(county_fips.to_numpy(), year, "very_low_income_4")
    hud_rents = (
        fair_market_rents.loc[fair_market_rents["year"] == nearest_fmr_year(year)]
        .pivot(index="bedrooms", columns="county_fips", values="value")
        .reindex(index=range(5), columns=county_fips)
        .to_numpy()
    )
    statewide = county_keys.isin(["FRANKLIN_COUNTY_VT", "GRAND_ISLE_COUNTY_VT"])
    return county_keys, very_low, hud_rents, statewide


class vt_renter_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont renter credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/154/06061",
        "https://legislature.vermont.gov/statutes/section/32/154/06066",
        "https://legislature.vermont.gov/statutes/section/32/151/05811",
        "https://www.huduser.gov/portal/datasets/il/il24/IncomeLimitsMethodology-FY24.pdf#page=7",
        "https://www.huduser.gov/portal/datasets/fmr.html",
    )
    defined_for = "vt_renter_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.vt.tax.income.credits.renter
        table_size = p.max_household_size
        tax_unit_size = tax_unit("tax_unit_size", period)
        size = clip(tax_unit_size, 1, table_size).astype(int)
        safe_county = county_key_for_lookup(
            tax_unit.household, period, "VT", "ADDISON_COUNTY_VT"
        )

        # Sections 6066(b)(2) and 5811(21)(C) include the deceased spouse
        # in the bedroom count of a surviving spouse filing unit.
        exemptions = tax_unit("exemptions_count", period)
        surviving_spouse = (
            tax_unit("filing_status", period) == FilingStatus.SURVIVING_SPOUSE
        )
        exemptions = exemptions + surviving_spouse
        full_credit_income_limit = p.income_limit_ami.thirty_percent[size][safe_county]
        partial_credit_income_limit = p.income_limit_ami.fifty_percent[size][
            safe_county
        ]
        year = period.start.year
        county_keys, very_low, hud_rents, statewide = _hud_renter_credit_bases(year)
        county_index = county_keys.get_indexer(safe_county.astype(str))
        area_count = where(statewide[county_index], (~statewide).sum(), 1)
        sizes, size_index = np.unique(tax_unit_size, return_inverse=True)
        # HUD adds eight percentage points of the four-person limit per
        # additional person. Use the HUD calculator's upward $50 rounding.
        size_percent = 100 + 8 * (sizes[:, None].astype(np.int64) - 4)
        rounded_very_low = 50 * np.ceil(size_percent * very_low / 5_000)
        preliminary_eli_four = 50 * np.ceil(0.6 * very_low / 50)
        preliminary_eli = 50 * np.ceil(size_percent * preliminary_eli_four / 5_000)
        income_year = min_(year, available_income_limit_years[-1])
        fpg = parameters(str(income_year)).gov.hhs.fpg
        poverty = (
            fpg.first_person.CONTIGUOUS_US
            + (sizes[:, None] - 1) * fpg.additional_person.CONTIGUOUS_US
        )
        # The poverty floor is in whole dollars. Cap it by the same rounded
        # HUD very low limit used for eligibility, before Vermont's multiplier.
        large_extremely_low = 10 * min_(
            rounded_very_low, max_(preliminary_eli, poverty)
        )
        large_very_low = rounded_very_low * (10 * p.very_low_income_limit_multiplier)
        # Scale income by the same denominator as the statewide average and
        # Vermont's multiplier so the phase-out preserves half-dollar ties.
        for limit in (large_very_low, large_extremely_low):
            limit[:, statewide] = limit[:, ~statewide].sum(axis=1, keepdims=True)
        large_tax_unit = tax_unit_size > table_size
        income_scale = where(large_tax_unit, 10 * area_count, 1)
        full_credit_income_limit = where(
            large_tax_unit,
            large_extremely_low[size_index, county_index],
            full_credit_income_limit,
        )
        partial_credit_income_limit = where(
            large_tax_unit,
            large_very_low[size_index, county_index],
            partial_credit_income_limit,
        )
        # Vermont uses the HUD vintage in effect on June 30 of the tax year.
        # The Vermont FY2027 schedule supplements the national rent table's
        # four-bedroom row. Smaller units use the latest bundled HUD vintage.
        if nearest_fmr_year(year) < 2027 <= year:
            four_bedroom = p.fy2027_four_bedroom_fmr[county_keys.to_numpy(dtype=str)]
            hud_rents = np.vstack((hud_rents[:4], four_bedroom))
        # Franklin and Grand Isle share the Burlington HUD area. Count each
        # area once and keep the sum to preserve half-dollar annual bases.
        hud_rents = where(
            statewide, hud_rents[:, ~statewide].sum(axis=1, keepdims=True), hud_rents
        )
        bedrooms = clip(exemptions, 0, 4)
        # HUD adds 15% of the four-bedroom rent for each additional bedroom.
        bedroom_percent = 100 + (100 * EXTRA_BEDROOM_FMR_INCREMENT) * max_(
            exemptions - 4.0, 0
        )
        annual_credit_base = (
            hud_rents[bedrooms, county_index]
            * bedroom_percent
            * (MONTHS_IN_YEAR * (100 * p.fmr_rate))
            / (10_000 * area_count)
        )
        # Vermont's published rent rows through four bedrooms end in 2025.
        if year <= 2025:
            table_rent = p.fair_market_rent[bedrooms][safe_county]
            annual_credit_base = where(
                exemptions > 4,
                annual_credit_base,
                table_rent * MONTHS_IN_YEAR * p.fmr_rate,
            )
        # The department rounds the credit amount to whole dollars, half up,
        # before applying the income phase-out: its 2021 calculator computes
        # ROUND(FMR * 12 * 10%, 0), and its published tables are whole dollars.
        base_credit_amount = np.floor(annual_credit_base + 0.5)

        # Compute what the spreadsheet calls the "percent rebate claimable"
        income = (
            tax_unit("vt_renter_credit_income", period).astype(float) * income_scale
        )
        income_diff = partial_credit_income_limit - income
        limit_gap = partial_credit_income_limit - full_credit_income_limit
        # The two limits coincide for some large tax units before 2024. No
        # income then falls between them, so the phase-out is never selected.
        income_threshold_diff = where(limit_gap > 0, limit_gap, 1)
        # Multiply before dividing so whole-dollar inputs preserve exact
        # half-dollar credits instead of floating-point values just below them.
        partial_credit_unsubsidized = (
            income_diff * base_credit_amount / income_threshold_diff
        )
        # If shared residence, reduce by a given fraction.
        shared_rent = tax_unit("rent_is_shared_with_another_tax_unit", period)
        shared_residence_reduction = shared_rent * p.shared_residence_reduction
        # if subsidized, get base credit
        has_housing_assistance = tax_unit.spm_unit("housing_assistance", period) > 0
        rent_amount = add(tax_unit, period, ["rent"])
        base_credit_subsidized = rent_amount * p.fmr_rate

        # Section 6066(b)(1)(D) uses gross rent paid for eligible subsidized
        # claimants throughout the income range.
        credit_value = select(
            [
                income > partial_credit_income_limit,
                has_housing_assistance,
                income <= full_credit_income_limit,
            ],
            [0, base_credit_subsidized, base_credit_amount],
            default=partial_credit_unsubsidized,
        )
        capped_credit = min_(credit_value, p.max_credit)
        unrounded = capped_credit * (1 - shared_residence_reduction)
        # 6066(c)(2): the claimant "may not be a person claimed as a dependent
        # by any taxpayer", an actual claim. On a joint return either spouse
        # may be the claimant, so only a return on which every filer is
        # claimed loses it.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        claimed = person("claimed_as_dependent_on_another_return", period)
        claimant_eligible = tax_unit.any(filer & ~claimed)
        # The department calculators use ROUND(..., 0): Calculator!G16 in
        # 2021-2022 and Calculator!G17 in 2023-2025. Credits are nonnegative,
        # so floor(x + 0.5) matches their half-up rounding at exact ties.
        return claimant_eligible * np.floor(unrounded + 0.5)
