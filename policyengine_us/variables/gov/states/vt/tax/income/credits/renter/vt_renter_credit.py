from functools import lru_cache

from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.fmr import fair_market_rents, nearest_fmr_year
from policyengine_us.parameters.gov.hud.income_limits import (
    available_income_limit_years,
    lookup_income_limit,
)
from policyengine_us.tools.geography.county_helpers import (
    county_is_in_state,
    load_county_fips_dataset,
    map_county_string_to_enum,
)
from policyengine_us.variables.gov.hud.hud_fair_market_rent import (
    EXTRA_BEDROOM_FMR_INCREMENT,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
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
    four_bedroom = (
        fair_market_rents.loc[
            (fair_market_rents["year"] == nearest_fmr_year(year))
            & (fair_market_rents["bedrooms"] == 4)
        ]
        .set_index("county_fips")["value"]
        .reindex(county_fips)
        .to_numpy(copy=True)
    )
    statewide = county_keys.isin(["FRANKLIN_COUNTY_VT", "GRAND_ISLE_COUNTY_VT"])
    # Franklin and Grand Isle share Chittenden's HUD area, so the mean of the
    # other counties counts each of Vermont's twelve HUD areas once.
    # Keep the sum so annualizing the statewide mean preserves half-dollar ties.
    four_bedroom[statewide] = four_bedroom[~statewide].sum()
    return county_keys, very_low, four_bedroom, statewide


class vt_renter_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont renter credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/154/06061",
        "https://legislature.vermont.gov/statutes/section/32/154/06066",
        "https://www.huduser.gov/portal/datasets/il/il24/IncomeLimitsMethodology-FY24.pdf#page=7",
        "https://www.huduser.gov/portal/datasets/fmr.html",
    )
    defined_for = "vt_renter_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.vt.tax.income.credits.renter
        table_size = p.max_household_size
        tax_unit_size = tax_unit("tax_unit_size", period)
        size = clip(tax_unit_size, 1, table_size).astype(int)
        household = tax_unit.household
        in_vt = household("state_code_str", period) == "VT"
        county = household("county_str", period)
        enum_county = household("county", period).decode_to_str()
        county = where(county_is_in_state(county, "VT"), county, enum_county)
        safe_county = where(
            in_vt & county_is_in_state(county, "VT"), county, "ADDISON_COUNTY_VT"
        )

        # Section 6066(b)(2) sizes bedrooms by personal exemptions, including
        # zero for a filer with no exemption.
        exemptions = tax_unit("exemptions_count", period)
        full_credit_income_limit = p.income_limit_ami.thirty_percent[size][safe_county]
        partial_credit_income_limit = p.income_limit_ami.fifty_percent[size][
            safe_county
        ]
        fmr = p.fair_market_rent[clip(exemptions, 0, table_size)][safe_county]

        year = period.start.year
        county_keys, very_low, four_bedroom, statewide = _hud_renter_credit_bases(year)
        county_index = county_keys.get_indexer(safe_county.astype(str))
        area_count = where(statewide[county_index], (~statewide).sum(), 1)
        sizes, size_index = np.unique(tax_unit_size, return_inverse=True)
        # HUD uses 132% of the four-person limit at size eight and adds
        # eight percentage points per additional person. HUD permits using
        # unrounded limits for sizes above eight.
        # The size factor is in hundredths. Keep the extended limits in
        # thousandths of a dollar to represent 60% and the 1.3 multiplier.
        size_percent = 100 + 8 * (sizes[:, None].astype(np.int64) - 4)
        very_low_hundredths = size_percent * very_low
        large_very_low = very_low_hundredths * (10 * p.very_low_income_limit_multiplier)
        income_year = min_(year, available_income_limit_years[-1])
        fpg = parameters(str(income_year)).gov.hhs.fpg
        poverty = (
            fpg.first_person.CONTIGUOUS_US
            + (sizes[:, None] - 1) * fpg.additional_person.CONTIGUOUS_US
        )
        large_extremely_low = min_(
            10 * very_low_hundredths, max_(6 * very_low_hundredths, 1_000 * poverty)
        )
        # Scale income by the same denominator as each limit. This keeps
        # repeating statewide averages exact through the phase-out.
        for limit in (large_very_low, large_extremely_low):
            limit[:, statewide] = limit[:, ~statewide].sum(axis=1, keepdims=True)
        large_tax_unit = tax_unit_size > table_size
        income_scale = where(large_tax_unit, 1_000 * area_count, 1)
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
        # HUD adds 15% of the four-bedroom rent for each additional bedroom.
        bedroom_percent = 100 + (100 * EXTRA_BEDROOM_FMR_INCREMENT) * (exemptions - 4.0)
        annual_credit_base = where(
            exemptions > table_size,
            four_bedroom[county_index]
            * bedroom_percent
            * (MONTHS_IN_YEAR * (100 * p.fmr_rate))
            / (10_000 * area_count),
            fmr * MONTHS_IN_YEAR * p.fmr_rate,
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
        percent_rebate_claimable = income_diff / income_threshold_diff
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

        # income > partial credit income limit, then credit is 0
        # income <= full credit income limit, then credit is fair market rent
        # income is between partial credit income limit and full credit income limit:
        ## if no subsidized: (partial credit income limit - income)/(partial credit income limit - full credit income limit) * fair market rent
        ## if subsidized: (partial credit income limit - income)/(partial credit income limit - full credit income limit) * actual pay rent amount * rent rate
        # for all of the above situations, multiply by the share rent rate if the the rental unit was shared
        high_income = income > partial_credit_income_limit
        low_income = income <= full_credit_income_limit
        mid_income = ~(high_income | low_income)
        credit_value = select(
            [
                low_income & ~has_housing_assistance,
                low_income & has_housing_assistance,
                mid_income & ~has_housing_assistance,
                mid_income & has_housing_assistance,
            ],
            [
                base_credit_amount,
                base_credit_subsidized,
                partial_credit_unsubsidized,
                percent_rebate_claimable * base_credit_subsidized,
            ],
            default=0,
        )
        # The renter credit may not exceed the statutory maximum (32 V.S.A.
        # 6066(b)(1)); 2026 Vt. Act 169 raises this for claim year 2027 only.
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
