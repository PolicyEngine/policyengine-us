from policyengine_us.model_api import *
from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


REGION_1_COUNTIES = (
    "ADAMS_COUNTY_CO",
    "ARAPAHOE_COUNTY_CO",
    "BOULDER_COUNTY_CO",
    "BROOMFIELD_COUNTY_CO",
    "DENVER_COUNTY_CO",
    "JEFFERSON_COUNTY_CO",
)
REGION_2_COUNTIES = (
    "CHEYENNE_COUNTY_CO",
    "CLEAR_CREEK_COUNTY_CO",
    "DOUGLAS_COUNTY_CO",
    "ELBERT_COUNTY_CO",
    "GILPIN_COUNTY_CO",
    "GRAND_COUNTY_CO",
    "JACKSON_COUNTY_CO",
    "KIT_CARSON_COUNTY_CO",
    "LARIMER_COUNTY_CO",
    "LOGAN_COUNTY_CO",
    "MORGAN_COUNTY_CO",
    "PARK_COUNTY_CO",
    "PHILLIPS_COUNTY_CO",
    "SEDGWICK_COUNTY_CO",
    "SUMMIT_COUNTY_CO",
    "WASHINGTON_COUNTY_CO",
    "WELD_COUNTY_CO",
    "YUMA_COUNTY_CO",
)
REGION_3_COUNTIES = (
    "ALAMOSA_COUNTY_CO",
    "BACA_COUNTY_CO",
    "BENT_COUNTY_CO",
    "CHAFFEE_COUNTY_CO",
    "CONEJOS_COUNTY_CO",
    "COSTILLA_COUNTY_CO",
    "CROWLEY_COUNTY_CO",
    "CUSTER_COUNTY_CO",
    "EL_PASO_COUNTY_CO",
    "FREMONT_COUNTY_CO",
    "HUERFANO_COUNTY_CO",
    "KIOWA_COUNTY_CO",
    "LAKE_COUNTY_CO",
    "LAS_ANIMAS_COUNTY_CO",
    "LINCOLN_COUNTY_CO",
    "MINERAL_COUNTY_CO",
    "OTERO_COUNTY_CO",
    "PROWERS_COUNTY_CO",
    "PUEBLO_COUNTY_CO",
    "RIO_GRANDE_COUNTY_CO",
    "SAGUACHE_COUNTY_CO",
    "TELLER_COUNTY_CO",
)
REGION_4_COUNTIES = (
    "ARCHULETA_COUNTY_CO",
    "DELTA_COUNTY_CO",
    "DOLORES_COUNTY_CO",
    "EAGLE_COUNTY_CO",
    "GARFIELD_COUNTY_CO",
    "GUNNISON_COUNTY_CO",
    "HINSDALE_COUNTY_CO",
    "LA_PLATA_COUNTY_CO",
    "MESA_COUNTY_CO",
    "MOFFAT_COUNTY_CO",
    "MONTEZUMA_COUNTY_CO",
    "MONTROSE_COUNTY_CO",
    "OURAY_COUNTY_CO",
    "PITKIN_COUNTY_CO",
    "RIO_BLANCO_COUNTY_CO",
    "ROUTT_COUNTY_CO",
    "SAN_JUAN_COUNTY_CO",
    "SAN_MIGUEL_COUNTY_CO",
)


def _explicit_colorado_county(household, year_period):
    """Return supplied household county names without first_county_in_state fallback.

    Follows the same per-row evidence pattern as in_ala.py: missing or
    invalid county_fips values resolve to UNKNOWN rather than silently
    falling back to Adams County (Region I, the highest Colorado ceiling).
    """
    simulation = household.simulation
    county_fips = np.asarray(household("county_fips", year_period)).astype(str)
    n = len(county_fips)
    resolved = np.full(n, "UNKNOWN", dtype=object)

    # Resolve valid 5-digit Colorado FIPS codes (allowing integer-like "8031" -> "08031").
    normalized_fips = np.array(
        [f.strip().zfill(5) if f.strip().isdigit() else f.strip() for f in county_fips],
        dtype=object,
    )
    known_fips = normalized_fips != ""
    if known_fips.any():
        fips_df = load_county_fips_dataset()
        merged = pd.merge(
            pd.DataFrame({"county_fips": normalized_fips[known_fips]}),
            fips_df,
            on="county_fips",
            how="left",
        )
        valid_fips = merged["county_name"].notna().to_numpy()
        if valid_fips.any():
            enum_ids = map_county_string_to_enum(
                merged.loc[valid_fips, "county_name"],
                merged.loc[valid_fips, "state"],
            ).to_numpy()
            known_indices = np.where(known_fips)[0]
            resolved[known_indices[valid_fips]] = [
                County._member_names_[idx] for idx in enum_ids
            ]

    county_supplied = has_input_for_period(simulation, "county", year_period)
    if simulation.is_over_dataset:
        holder = simulation.get_holder("county")
        county_supplied |= bool(holder.get_input_periods(simulation.branch_name))
    if county_supplied:
        county_vals = household("county", year_period).decode_to_str()
        resolved = np.where(county_vals != "UNKNOWN", county_vals, resolved)

    if has_input_for_period(simulation, "county_str", year_period):
        raw_cstr = np.asarray(household("county_str", year_period))
        county_str_vals = np.array(
            [
                v.decode("utf-8", errors="replace")
                if isinstance(v, (bytes, np.bytes_))
                else ("" if v is None else str(v))
                for v in raw_cstr.tolist()
            ],
            dtype=object,
        )
        known_str = (county_str_vals != "") & (county_str_vals != "UNKNOWN")
        resolved = np.where(known_str, county_str_vals, resolved)

    return resolved


class co_medicaid_ltss_income_trust_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Colorado Medicaid LTSS income trust invalid"
    definition_period = MONTH
    documentation = (
        "Under C.R.S. § 15-14-412.7(3) and 10 CCR 2505-10 § 8.100.7.E.6.a.i.a, "
        "a Colorado Medicaid Income Trust (Miller Trust) is invalid when: "
        "(1) the applicant's total monthly gross income before trust deposits "
        "(excluding non-countable long-term care insurance receipts under "
        "§ 8.100.7.C.3, compared at exact cent precision in float64) equals "
        "or exceeds the average private-pay monthly nursing facility cost "
        "for the applicant's county region (HCPF OM 25-073); "
        "(2) any earned income is deposited into the trust (Colorado restricts "
        "income trust funding to monthly unearned income); or "
        "(3) the applicant is an acute/general hospital inpatient "
        "(medicaid_ltss_is_hospital_inpatient), because Colorado excludes "
        "hospital stays from the over-cap Income Trust route under "
        "10 CCR 2505-10 § 8.100.7.A.2.e while still allowing under-cap "
        "hospital stays. Missing or unrecognized counties "
        "and invalid FIPS codes resolve conservatively to the lowest regional "
        "ceiling rather than falling back to Adams County (Region I)."
    )
    reference = (
        "https://olls.info/crs/crs2026-title-15.htm",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://hcpf.colorado.gov/sites/hcpf/files/HCPF%20OM%2025-073%202026%20Social%20Security%20Cost%20of%20Living%20Adjustments.pdf#page=3",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        if not np.any(state == state.possible_values.CO):
            return np.zeros(person.count, dtype=bool)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.co.income_trust.regional_limit
        county = _explicit_colorado_county(person.household, period.this_year)
        lowest_limit = min_(
            min_(p.region_1, p.region_2),
            min_(p.region_3, p.region_4),
        )
        regional_limit = select(
            [
                np.isin(county, REGION_1_COUNTIES),
                np.isin(county, REGION_2_COUNTIES),
                np.isin(county, REGION_3_COUNTIES),
                np.isin(county, REGION_4_COUNTIES),
            ],
            [p.region_1, p.region_2, p.region_3, p.region_4],
            default=lowest_limit,
        )
        earned_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_gross_earned_income", period), dtype=np.float64
            ),
            0.0,
        )
        unearned_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_gross_unearned_income", period), dtype=np.float64
            ),
            0.0,
        )
        ltci_64 = np.minimum(
            np.maximum(
                np.asarray(
                    person("medicaid_ltss_long_term_care_insurance_income", period),
                    dtype=np.float64,
                ),
                0.0,
            ),
            unearned_64,
        )
        pre_trust_cents = np.round(
            earned_64 + np.maximum(unearned_64 - ltci_64, 0.0), 2
        )
        limit_cents = np.round(np.asarray(regional_limit, dtype=np.float64), 2)
        over_regional_ceiling = pre_trust_cents >= limit_cents
        has_earned_deposit = (
            max_(person("medicaid_ltss_earned_income_deposited_to_qit", period), 0) > 0
        )
        is_hospital = ltss_is_hospital_inpatient_at(person, period, parameters)
        return (state == state.possible_values.CO) & (
            over_regional_ceiling | has_earned_deposit | is_hospital
        )
