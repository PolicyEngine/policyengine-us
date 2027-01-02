from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    in_medicaid_facility,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _co_resident_spouse_index,
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.nj.njdhs.ssp.nj_ssp_care_setting import (
    NJSSPCareSetting,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


def spouse_declines_ssi(person, period):
    # SI 01415.058 J.1 includes a spouse who chooses not to apply.
    spouse = _ssi_spouse_index(person, period)
    claims = person("takes_up_ssi_if_eligible", period.this_year)
    return (spouse >= 0) & claims & ~claims[np.maximum(spouse, 0)]


class NJSSPLivingArrangement(Enum):
    LIVING_ALONE_OR_WITH_OTHERS = "Living alone or with others"
    LIVING_ONLY_WITH_INELIGIBLE_SPOUSE = "Living only with an ineligible spouse"
    CONGREGATE_CARE = "Certified congregate care"
    RESIDENTIAL_HEALTH_CARE = "Certified residential health care"
    HOUSEHOLD_OF_ANOTHER = "Household of another"
    MEDICAID_INSTITUTION = "Medicaid institution"
    NONE = "No supplement"


class nj_ssp_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "New Jersey SSP living arrangement"
    definition_period = MONTH
    defined_for = StateCode.NJ
    possible_values = NJSSPLivingArrangement
    default_value = NJSSPLivingArrangement.NONE
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#j1",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415025NY",
        # Sections E.3 and F.4
        "https://secure.ssa.gov/poms.nsf/lnx/0500520140",
        "https://www.law.cornell.edu/cfr/text/20/416.2040",
    )
    documentation = """
    A separately purchasing couple sharing an address with others, or a couple
    living only with foster children, can set the ineligible-spouse variation
    explicitly after the state's household determination.
    """

    def formula(person, period, parameters):
        care = person("nj_ssp_care_setting", period)
        federal = person("ssi_federal_living_arrangement", period)
        medical = in_medicaid_facility(person, period)
        # 42 U.S.C. 1382(e)(1)(G) and 20 CFR 416.2040(c): a protected
        # temporary stay keeps the supplement of the home.
        other_medical = (
            person("ssi_lives_in_medical_treatment_facility", period)
            & ~medical
            & ~person("ssi_temporary_institutionalization_applies", period)
        )
        ineligible_spouse = (
            _ssi_couple_total(
                person,
                period.this_year,
                person("is_ssi_ineligible_spouse", period.this_year).astype(int),
            )
            > 0
        )
        # SSI counts no ineligible spouse without a residence, but "A transient
        # recipient who co-exists only with an ineligible spouse also qualifies
        # as OS code C" (SI 01415.058 J.1).
        spouse = _co_resident_spouse_index(person, period.this_year)
        abd = person("is_ssi_aged_blind_disabled", period.this_year)
        ineligible_spouse = ineligible_spouse | (
            person.household("is_homeless", period.this_year)
            & (spouse >= 0)
            & (abd != abd[np.maximum(spouse, 0)])
        )
        no_others = person.household.nb_persons() == 2
        return select(
            [
                (care == NJSSPCareSetting.EXCLUDED) | other_medical,
                medical,
                care == NJSSPCareSetting.CONGREGATE_CARE,
                care == NJSSPCareSetting.RESIDENTIAL_HEALTH_CARE,
                federal == SSIFederalLivingArrangement.ANOTHER_PERSONS_HOUSEHOLD,
                (ineligible_spouse | spouse_declines_ssi(person, period)) & no_others,
            ],
            [
                NJSSPLivingArrangement.NONE,
                NJSSPLivingArrangement.MEDICAID_INSTITUTION,
                NJSSPLivingArrangement.CONGREGATE_CARE,
                NJSSPLivingArrangement.RESIDENTIAL_HEALTH_CARE,
                NJSSPLivingArrangement.HOUSEHOLD_OF_ANOTHER,
                NJSSPLivingArrangement.LIVING_ONLY_WITH_INELIGIBLE_SPOUSE,
            ],
            default=NJSSPLivingArrangement.LIVING_ALONE_OR_WITH_OTHERS,
        )
