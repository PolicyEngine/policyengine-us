from policyengine_us.model_api import *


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


class co_medicaid_ltss_income_trust_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Colorado Medicaid LTSS income trust invalid due to regional ceiling"
    definition_period = MONTH
    documentation = (
        "Under C.R.S. § 15-14-412.7(3) and 10 CCR 2505-10 § 8.100.7.E.6.b, "
        "a Colorado Medicaid Income Trust (Miller Trust) is valid only when "
        "the applicant's total monthly gross income before trust deposits "
        "(excluding non-countable long-term care insurance receipts under "
        "§ 8.100.7.C.3) is strictly less than the average private-pay "
        "monthly nursing facility cost for the applicant's county region "
        "(HCPF OM 25-073). PolicyEngine defaults an unspecified Colorado "
        "household county to Adams County (Region I); supply county "
        "explicitly to test Regions II through IV (any unrecognized county "
        "falls back to the lowest regional ceiling). "
        "Colorado Income Trusts apply to nursing-facility and HCBS care "
        "and do not cover acute hospital stays."
    )
    reference = (
        "https://olls.info/crs/crs2026-title-15.htm",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://hcpf.colorado.gov/sites/hcpf/files/HCPF%20OM%2025-073%202026%20Social%20Security%20Cost%20of%20Living%20Adjustments.pdf#page=3",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.co.income_trust.regional_limit
        county = person.household("county_str", period.this_year)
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
        earned = max_(person("medicaid_ltss_gross_earned_income", period), 0)
        unearned = max_(person("medicaid_ltss_gross_unearned_income", period), 0)
        ltci = min_(
            max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0),
            unearned,
        )
        pre_trust_income = earned + max_(unearned - ltci, 0)
        return (state == state.possible_values.CO) & (
            pre_trust_income >= np.float32(regional_limit)
        )
