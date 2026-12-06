import pandas as pd
from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)

# All 37 Louisiana parishes delineated within a Metropolitan Statistical Area
# in OMB Bulletin No. 23-01 (List 2, July 21, 2023) for CMS-approved SPA
# LA-23-0002 (pp. 8-9: Urban = "Within a metropolitan statistical area.").
LA_MSA_PARISH_NAMES = frozenset(
    (
        "ACADIA_PARISH_LA",  # 22001 (Lafayette, LA MSA)
        "ASCENSION_PARISH_LA",  # 22005 (Baton Rouge, LA MSA)
        "ASSUMPTION_PARISH_LA",  # 22007 (Baton Rouge, LA MSA)
        "BOSSIER_PARISH_LA",  # 22015 (Shreveport-Bossier City, LA MSA)
        "CADDO_PARISH_LA",  # 22017 (Shreveport-Bossier City, LA MSA)
        "CALCASIEU_PARISH_LA",  # 22019 (Lake Charles, LA MSA)
        "CAMERON_PARISH_LA",  # 22023 (Lake Charles, LA MSA)
        "DE_SOTO_PARISH_LA",  # 22031 (Shreveport-Bossier City, LA MSA)
        "EAST_BATON_ROUGE_PARISH_LA",  # 22033 (Baton Rouge, LA MSA)
        "EAST_FELICIANA_PARISH_LA",  # 22037 (Baton Rouge, LA MSA)
        "GRANT_PARISH_LA",  # 22043 (Alexandria, LA MSA)
        "IBERVILLE_PARISH_LA",  # 22047 (Baton Rouge, LA MSA)
        "JEFFERSON_PARISH_LA",  # 22051 (New Orleans-Metairie, LA MSA)
        "JEFFERSON_DAVIS_PARISH_LA",  # 22053 (Lake Charles, LA MSA)
        "LAFAYETTE_PARISH_LA",  # 22055 (Lafayette, LA MSA)
        "LAFOURCHE_PARISH_LA",  # 22057 (Houma-Bayou Cane-Thibodaux, LA MSA)
        "LIVINGSTON_PARISH_LA",  # 22063 (Baton Rouge, LA MSA)
        "MOREHOUSE_PARISH_LA",  # 22067 (Monroe, LA MSA)
        "ORLEANS_PARISH_LA",  # 22071 (New Orleans-Metairie, LA MSA)
        "OUACHITA_PARISH_LA",  # 22073 (Monroe, LA MSA)
        "PLAQUEMINES_PARISH_LA",  # 22075 (New Orleans-Metairie, LA MSA)
        "POINTE_COUPEE_PARISH_LA",  # 22077 (Baton Rouge, LA MSA)
        "RAPIDES_PARISH_LA",  # 22079 (Alexandria, LA MSA)
        "RICHLAND_PARISH_LA",  # 22083 (Monroe, LA MSA)
        "ST_BERNARD_PARISH_LA",  # 22087 (New Orleans-Metairie, LA MSA)
        "ST_CHARLES_PARISH_LA",  # 22089 (New Orleans-Metairie, LA MSA)
        "ST_HELENA_PARISH_LA",  # 22091 (Baton Rouge, LA MSA)
        "ST_JAMES_PARISH_LA",  # 22093 (New Orleans-Metairie, LA MSA)
        "ST_JOHN_THE_BAPTIST_PARISH_LA",  # 22095 (New Orleans-Metairie, LA MSA)
        "ST_MARTIN_PARISH_LA",  # 22099 (Lafayette, LA MSA)
        "ST_TAMMANY_PARISH_LA",  # 22103 (Slidell-Mandeville-Covington, LA MSA)
        "TANGIPAHOA_PARISH_LA",  # 22105 (Hammond, LA MSA)
        "TERREBONNE_PARISH_LA",  # 22109 (Houma-Bayou Cane-Thibodaux, LA MSA)
        "UNION_PARISH_LA",  # 22111 (Monroe, LA MSA)
        "VERMILION_PARISH_LA",  # 22113 (Lafayette, LA MSA)
        "WEST_BATON_ROUGE_PARISH_LA",  # 22121 (Baton Rouge, LA MSA)
        "WEST_FELICIANA_PARISH_LA",  # 22125 (Baton Rouge, LA MSA)
    )
)


def _explicit_louisiana_parish(household, year_period):
    """Resolve supplied Louisiana parish without first_county_in_state fallback."""
    simulation = household.simulation
    county_fips = np.asarray(household("county_fips", year_period)).astype(str)
    n = len(county_fips)
    resolved = np.full(n, "UNKNOWN", dtype=object)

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
                v.decode("utf-8", errors="ignore")
                if isinstance(v, (bytes, np.bytes_))
                else str(v)
                for v in raw_cstr
            ],
            dtype=object,
        )
        known_str = (county_str_vals != "") & (county_str_vals != "UNKNOWN")
        resolved = np.where(known_str, county_str_vals, resolved)

    return resolved


class LaMedicaidLTSSParishRegion(Enum):
    URBAN = "Urban parish (within an OMB Metropolitan Statistical Area per approved SPA LA-23-0002)"
    RURAL = "Rural parish (outside an OMB Metropolitan Statistical Area)"


class la_medicaid_ltss_parish_region(Variable):
    value_type = Enum
    possible_values = LaMedicaidLTSSParishRegion
    default_value = LaMedicaidLTSSParishRegion.RURAL
    entity = Person
    label = "Louisiana Medicaid LTSS parish MNIES region"
    definition_period = MONTH
    documentation = (
        "Derives whether a Louisiana Medicaid LTSS applicant resides in an "
        "urban parish within an OMB-delineated Metropolitan Statistical Area "
        "($100/month single MNIES under CMS-approved SPA LA-23-0002 pp. 8-9 "
        "and OMB Bulletin No. 23-01 List 2, governing over the four-parish "
        "list in Louisiana Medicaid Eligibility Manual Table Z-300; see "
        "conflict us-la:medicaid-ltss-mnies-urban-msa-vs-four-parishes) or a "
        "rural parish outside an MSA ($92/month single MNIES) under La. "
        "Admin. Code tit. 50, § III-2313 for Long-Term Care Spend-Down "
        "Medically Needy (LTC SD MNP) budgeting. Resolves automatically from "
        "household county_fips, county, or county_str when supplied (without "
        "first_county_in_state fallback), and defaults to RURAL ($92) when "
        "geography is unspecified."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/LA-23-0002.pdf#page=8",
        "https://www.whitehouse.gov/wp-content/uploads/2023/07/OMB-Bulletin-23-01.pdf#page=48",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2313",
    )

    def formula(person, period, parameters):
        parish_names = _explicit_louisiana_parish(person.household, period.this_year)
        in_msa = np.isin(parish_names, list(LA_MSA_PARISH_NAMES))
        return where(
            in_msa,
            LaMedicaidLTSSParishRegion.URBAN,
            LaMedicaidLTSSParishRegion.RURAL,
        )
