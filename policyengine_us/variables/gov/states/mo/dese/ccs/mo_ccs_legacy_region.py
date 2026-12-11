from policyengine_us.model_api import *


class MOCCSLegacyRegion(Enum):
    MSA001C1 = "MSA001C1"
    MSA001N1 = "MSA001N1"
    MSA001N2 = "MSA001N2"
    MSA002C1 = "MSA002C1"
    MSA002N1 = "MSA002N1"
    MSA002N2 = "MSA002N2"
    MSA003C1 = "MSA003C1"
    MSA003N1 = "MSA003N1"
    MSA003N2 = "MSA003N2"
    MSA004C1 = "MSA004C1"
    MSA005C1 = "MSA005C1"
    MSA005N1 = "MSA005N1"
    MSA006C1 = "MSA006C1"
    MSA006N1 = "MSA006N1"
    MSA007C1 = "MSA007C1"
    MSA007N1 = "MSA007N1"
    MSA008M1 = "MSA008M1"
    MSA008M2 = "MSA008M2"
    MSA009R1 = "MSA009R1"


class mo_ccs_legacy_region(Variable):
    value_type = Enum
    entity = Household
    possible_values = MOCCSLegacyRegion
    default_value = MOCCSLegacyRegion.MSA009R1
    definition_period = MONTH
    label = "Missouri Child Care Subsidy pre-October 2025 geographic region"
    defined_for = StateCode.MO
    reference = "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/02/2024_MO_DESE_MRS_Report_FINAL_0.pdf#page=10"

    def formula(household, period, parameters):
        county = household("county_str", period.this_year)
        p = parameters(period).gov.states.mo.dese.ccs.rates.legacy_licensed_center
        regions = list(MOCCSLegacyRegion)
        return select(
            [np.isin(county, p.counties[region.name]) for region in regions],
            regions,
            default=MOCCSLegacyRegion.MSA009R1,
        )
