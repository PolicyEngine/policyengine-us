from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_absent_spouse_total,
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.states.ny.otda.ssp.ny_ssp_care_setting import (
    NYSSPCareSetting,
)


class NYSSPLivingArrangement(Enum):
    LIVING_ALONE = "Living alone"
    LIVING_WITH_OTHERS = "Living with others"
    FAMILY_CARE = "Certified congregate care level I"
    RESIDENTIAL_CARE = "Certified congregate care level II"
    ENHANCED_RESIDENTIAL_CARE = "Certified congregate care level III"
    RESIDENTIAL_HEALTH_CARE_FACILITY = "Residential health care facility"
    DEVELOPMENTAL_OR_MENTAL_HEALTH_FACILITY = (
        "OPWDD intermediate care facility or OMH hospital"
    )
    NONE = "No eligible New York living arrangement"


class ny_ssp_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "New York State Supplement Program living arrangement"
    definition_period = MONTH
    defined_for = StateCode.NY
    possible_values = NYSSPLivingArrangement
    default_value = NYSSPLivingArrangement.NONE
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-398-4.5",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-398-3.4",
    )
    documentation = """
    Care levels and designated facilities come from ny_ssp_care_setting.
    Residents of medical facilities where Medicaid pays more than half the
    cost default to a residential health care facility (nursing home). Set
    this variable for every member of the household only for the separate-food,
    room-and-board, homemaker or aide cases that 18 NYCRR 398-4.5(a)(1) counts
    as living alone. A family care resident counts through their own
    ny_ssp_care_setting.
    """

    def formula(person, period, parameters):
        la = NYSSPLivingArrangement
        care = person("ny_ssp_care_setting", period)
        federal = person("ssi_federal_living_arrangement", period)
        medical = federal == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        in_facility = person("ssi_lives_in_medical_treatment_facility", period)
        designated = care == NYSSPCareSetting.DEVELOPMENTAL_OR_MENTAL_HEALTH_FACILITY
        # A child whose $30 rate depends on private insurance gets nothing in a
        # public facility (Social Services Law 209(1)(d); POMS SI 00520.011 F.4).
        # NOTE: elsewhere 18 NYCRR 398-3.2(d) asks that Medicaid pay at least half.
        # No input holds that share, so all these children count as medical.
        private_insurance = person(
            "ssi_medical_facility_rate_due_to_combined_coverage", period
        )
        public = person("ssi_in_public_institution_full_month", period)
        excluded = (
            (care == NYSSPCareSetting.EXCLUDED)
            | ((in_facility | designated) & ~medical)
            | (private_insurance & public)
        )
        other = federal == SSIFederalLivingArrangement.ANOTHER_PERSONS_HOUSEHOLD
        joint = person("ssi_couple_computation_applies", period)
        # 18 NYCRR 398-4.5(a) defines living alone by the private household.
        # Foster children ((a)(1)(vi), (a)(2)(ii)), family care residents
        # ((a)(1)(viii)) and members living in a facility or another care
        # setting do not end it. The count leaves out the person themselves,
        # so their own foster status does not matter.
        housemate = (
            ~person("is_in_foster_care", period)
            & ~in_facility
            & (care == NYSSPCareSetting.NONE)
        )
        housemates = person.household.sum(housemate) - housemate
        # A spouse who lived apart all year isn't in the private household.
        housemates = housemates - _ssi_absent_spouse_total(
            person, period.this_year, housemate.astype(int)
        )
        spouse = (
            _ssi_couple_total(person, period.this_year, housemate.astype(int))
            - housemate
        )
        alone = housemates == where(joint, spouse, 0)
        minor = person("ny_ssp_is_minor", period.this_year)
        return select(
            [
                excluded,
                medical & designated,
                medical,
                care == NYSSPCareSetting.FAMILY_CARE,
                care == NYSSPCareSetting.RESIDENTIAL_CARE,
                care == NYSSPCareSetting.ENHANCED_RESIDENTIAL_CARE,
                other | minor | ~alone,
            ],
            [
                la.NONE,
                la.DEVELOPMENTAL_OR_MENTAL_HEALTH_FACILITY,
                la.RESIDENTIAL_HEALTH_CARE_FACILITY,
                la.FAMILY_CARE,
                la.RESIDENTIAL_CARE,
                la.ENHANCED_RESIDENTIAL_CARE,
                la.LIVING_WITH_OTHERS,
            ],
            default=la.LIVING_ALONE,
        )
