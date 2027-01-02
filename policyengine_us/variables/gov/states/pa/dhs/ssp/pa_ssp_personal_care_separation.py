from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class pa_ssp_personal_care_separation(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania personal care placement separates spouses for SSI"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#k2b",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415010PHI",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005030",
    )

    def formula(person, period, parameters):
        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_row = max_(spouse, 0)
        care = person("pa_ssp_care_home", period)
        care_homes = care.possible_values
        # Use residence inputs here because the federal living arrangement
        # can depend on a spouse's deemed income.
        in_medicaid_facility = person(
            "ssi_lives_in_medical_treatment_facility", period
        ) & person("ssi_medicaid_pays_majority_of_care", period)
        in_care = (care == care_homes.PERSONAL_CARE) & ~in_medicaid_facility
        previous_care = person("pa_ssp_care_home", period.last_month)
        # Continuing care prevents a new couple move month. Each current
        # resident also needs prior history to establish a new placement.
        no_documented_move = (previous_care == care_homes.PERSONAL_CARE) | (
            in_care & (previous_care == care_homes.UNKNOWN)
        )
        return (
            (spouse >= 0)
            & (in_care | in_care[spouse_row])
            & (no_documented_move | no_documented_move[spouse_row])
        )
