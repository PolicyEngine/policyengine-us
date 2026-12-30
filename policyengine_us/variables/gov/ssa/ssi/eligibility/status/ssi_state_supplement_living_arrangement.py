from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    supplement_ignores_limit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
    household_arrangements,
)


class ssi_state_supplement_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "SSI living arrangement for state supplements that SSA pays"
    documentation = (
        "The federal living arrangement, except for a child whose $30 rate "
        "depends on private insurance. Medicaid doesn't pay most of that "
        "child's care, so the child keeps the arrangement that would apply "
        "without the $30 limit. This assumes a private medical facility "
        "unless ssi_in_public_institution_full_month is true. A child in a "
        "public institution keeps the federal arrangement."
    )
    definition_period = MONTH
    possible_values = SSIFederalLivingArrangement
    default_value = SSIFederalLivingArrangement.OWN_HOUSEHOLD
    # C.6 and F.4: the child gets the state supplement "that would apply to
    # them if they were not subject to the $30 payment limit".
    reference = "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500520011"

    def formula(person, period, parameters):
        federal = person("ssi_federal_living_arrangement", period)
        combined = supplement_ignores_limit(person, period)
        if not combined.any():
            return federal
        arrangements = SSIFederalLivingArrangement
        parental, another = household_arrangements(person, period)
        return select(
            [
                combined & parental,
                combined & another,
                combined,
                federal == arrangements.MEDICAL_TREATMENT_FACILITY,
                federal == arrangements.CHILD_IN_PARENTAL_HOUSEHOLD,
                federal == arrangements.ANOTHER_PERSONS_HOUSEHOLD,
            ],
            [
                arrangements.CHILD_IN_PARENTAL_HOUSEHOLD,
                arrangements.ANOTHER_PERSONS_HOUSEHOLD,
                arrangements.OWN_HOUSEHOLD,
                arrangements.MEDICAL_TREATMENT_FACILITY,
                arrangements.CHILD_IN_PARENTAL_HOUSEHOLD,
                arrangements.ANOTHER_PERSONS_HOUSEHOLD,
            ],
            default=arrangements.OWN_HOUSEHOLD,
        )
