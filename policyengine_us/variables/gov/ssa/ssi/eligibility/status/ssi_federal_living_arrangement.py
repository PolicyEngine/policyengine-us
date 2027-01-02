from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_has_ineligible_resident_parent import (
    _ssi_resident_parent_status,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)


class SSIFederalLivingArrangement(Enum):
    OWN_HOUSEHOLD = "Own household"
    ANOTHER_PERSONS_HOUSEHOLD = "Another person's household"
    CHILD_IN_PARENTAL_HOUSEHOLD = "Child in parental household"
    MEDICAL_TREATMENT_FACILITY = "Medical treatment facility"


def household_arrangements(person, period):
    """Whether each person fits the parental or another person's household.

    A caller tests these in order, after any medical facility test.
    """
    # 20 CFR 416.1160(d) and 416.1165 require the child's own parent.
    # Under 416.1132(b)(3) a parent whose income SSI deems is never the
    # other person. When that parent lives there too, 416.1148 still
    # applies the one-third reduction or the presumed value.
    in_another_household = person("ssi_lives_in_another_persons_household", period)
    resident_parent, uncertain = _ssi_resident_parent_status(person, period)
    child_in_parental = (
        (~in_another_household | uncertain)
        & _ssi_parental_deeming_child(person, period)
        & resident_parent
    )

    # 20 CFR § 416.1131–1133: In another person's household
    # AND receives shelter AND others pay all meals (the
    # one-third reduction gateway conditions)
    another_household = (
        in_another_household
        & person("ssi_receives_shelter_from_others_in_household", period)
        & person("ssi_others_pay_all_meals", period)
    )
    return child_in_parental, another_household


class ssi_federal_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "SSI federal living arrangement"
    definition_period = MONTH
    possible_values = SSIFederalLivingArrangement
    default_value = SSIFederalLivingArrangement.OWN_HOUSEHOLD
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1132",
        "https://www.law.cornell.edu/cfr/text/20/416.1131",
        "https://www.law.cornell.edu/cfr/text/20/416.1148",
        "https://www.law.cornell.edu/cfr/text/20/416.1165",
        "https://www.ecfr.gov/current/title-20/section-416.212",
        "https://www.ecfr.gov/current/title-20/section-416.414",
    )

    def formula(person, period, parameters):
        # Classification priority: medical facility first, then child
        # in parental household or another person's household,
        # then own household as residual.
        # Section 416.212 continues the ordinary community calculation.
        # Keep the underlying coverage test intact for section 416.211.
        is_medical_facility = person(
            "ssi_medical_facility_rate_applies", period
        ) & ~person("ssi_temporary_institutionalization_applies", period)
        return select(
            [is_medical_facility, *household_arrangements(person, period)],
            [
                SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY,
                SSIFederalLivingArrangement.CHILD_IN_PARENTAL_HOUSEHOLD,
                SSIFederalLivingArrangement.ANOTHER_PERSONS_HOUSEHOLD,
            ],
            default=SSIFederalLivingArrangement.OWN_HOUSEHOLD,
        )
