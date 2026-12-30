from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.income.earned.de_tanf_earned_income_disregard_month import (
    received_tanf,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def tanf_participant(spm_unit, period):
    receipt = received_tanf(spm_unit, period)
    year = period.this_year
    # Calculating the grant can itself require child care expenses.
    if not has_input_for_period(spm_unit.simulation, "tanf", year):
        return receipt
    annual_only = spm_unit("tanf", year) > 0
    # An explicit enrollment decision (even false) or a positive receipt
    # gives this family a monthly history. A default false receipt does not.
    for month in year.get_subperiods(MONTH):
        if not np.any(annual_only):
            break
        annual_only &= ~(
            reported(spm_unit, "is_tanf_enrolled", month)
            | spm_unit("receives_tanf", month)
        )
    return receipt | annual_only


class sc_ccap_activity_and_care_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets South Carolina CCAP activity and care requirements"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=59",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=62",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=89",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        activity = spm_unit("sc_ccap_activity_eligible", period)
        standard = person("sc_ccap_meets_minimum_care_hours", period)
        # Use the reported care schedule for active TANF participants who
        # satisfy the modeled activity check.
        unit = spm_unit.reference_entity
        participant = unit.project(tanf_participant(unit, period))
        tanf_care = participant & person("sc_ccap_in_care", period)
        protected = person("sc_ccap_protected_care_hours", period) > 0
        return (activity & (standard | tanf_care)) | protected
