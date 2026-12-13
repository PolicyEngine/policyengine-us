from policyengine_us.model_api import *


class MOCCSMSA(Enum):
    MSA001C1 = "St. Charles and St. Louis counties and St. Louis city"
    MSA001N1 = "Franklin and Jefferson counties"
    MSA001N2 = "Lincoln, Warren and Washington counties"
    MSA002C1 = "Clay, Jackson and Platte counties"
    MSA002N1 = "Cass, Lafayette and Ray counties"
    MSA002N2 = "Bates, Caldwell and Clinton counties"
    MSA003C1 = "Greene County"
    MSA003N1 = "Christian County"
    MSA003N2 = "Dallas, Polk and Webster counties"
    MSA004C1 = "Jasper and Newton counties"
    MSA005C1 = "Boone County"
    MSA005N1 = "Howard County"
    MSA006C1 = "Buchanan County"
    MSA006N1 = "Andrew and DeKalb counties"
    MSA007C1 = "Cole County"
    MSA007N1 = "Callaway, Moniteau and Osage counties"
    MSA008M1 = "Micropolitan areas"
    MSA008M2 = "Johnson County"
    MSA009R1 = "Remainder of the state"


class mo_ccs_msa(Variable):
    value_type = Enum
    entity = Household
    possible_values = MOCCSMSA
    default_value = MOCCSMSA.MSA009R1
    definition_period = YEAR
    label = "Missouri Child Care Subsidy rate region before October 2025"
    defined_for = StateCode.MO
    reference = "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/02/2024_MO_DESE_MRS_Report_FINAL_0.pdf#page=10"

    def formula(household, period, parameters):
        county = household("county_str", period)
        counties = parameters(period).gov.states.mo.dese.ccs.rates.msa.counties
        regions = list(MOCCSMSA)
        return select(
            [np.isin(county, counties[region.name]) for region in regions],
            regions,
            default=MOCCSMSA.MSA009R1,
        )
