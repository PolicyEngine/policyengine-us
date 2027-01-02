from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    in_medicaid_facility,
)
from policyengine_us.variables.gov.states.hi.dhs.oss.hi_oss_care_facility_type import (
    HIOSSCareFacilityType,
)


class HIOSSLivingArrangement(Enum):
    COMMUNITY_CARE = "Community care foster family home"
    DOMICILIARY_CARE_I = "Domiciliary care facility with 5 or fewer residents"
    DOMICILIARY_CARE_II = "Domiciliary care facility with 6 or more residents"
    MEDICAID_INSTITUTION = "Medicaid institution paying more than 50% of care cost"
    NONE = "Not in a qualifying facility"


class hi_oss_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "Hawaii OSS living arrangement"
    definition_period = MONTH
    defined_for = StateCode.HI
    possible_values = HIOSSLivingArrangement
    default_value = HIOSSLivingArrangement.NONE
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501415210SF",
        "https://secure.ssa.gov/POMS.NSF/lnx/0501415057",
    )

    def formula(person, period, parameters):
        federal_la = person("ssi_federal_living_arrangement", period)
        in_medical_facility = (
            federal_la == federal_la.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        # SI SF01415.210 E assigns code Z to "a child under age 18" whose
        # federal facility rate comes from private insurance, alone or together
        # with Medicaid. Medicaid itself must pay more than half for a code D
        # supplement. An adult's federal rate never rests on private insurance.
        age = person("age_in_month", period)
        private_insurance = (
            in_medical_facility & ~in_medicaid_facility(person, period)
        ) | (
            (age < 18)
            & person("ssi_private_insurance_helps_pay_majority_of_care", period)
            & ~person("ssi_medicaid_pays_majority_of_care", period)
        )
        care_type = person("hi_oss_care_facility_type", period)
        p = parameters(period).gov.states.hi.dhs.oss
        meets_community_care_age = age >= p.community_care_minimum_age
        LA = HIOSSLivingArrangement
        CFT = HIOSSCareFacilityType
        return select(
            [
                in_medical_facility & private_insurance,
                in_medical_facility,
                (care_type == CFT.COMMUNITY_CARE) & meets_community_care_age,
                care_type == CFT.DOMICILIARY_CARE_I,
                care_type == CFT.DOMICILIARY_CARE_II,
            ],
            [
                LA.NONE,
                LA.MEDICAID_INSTITUTION,
                LA.COMMUNITY_CARE,
                LA.DOMICILIARY_CARE_I,
                LA.DOMICILIARY_CARE_II,
            ],
            default=LA.NONE,
        )
