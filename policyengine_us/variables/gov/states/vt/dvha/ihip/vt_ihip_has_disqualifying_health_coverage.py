from policyengine_us.model_api import *


class vt_ihip_has_disqualifying_health_coverage(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Immigrant Health Insurance Plan disqualifying health coverage"
    documentation = (
        "Whether a person has health coverage that makes them insured under "
        "Vermont's Immigrant Health Insurance Plan rule. The plan covers "
        "children under 19 and pregnant people whose immigration status bars "
        "Medicaid only when they are otherwise uninsured. "
        "is_medicaid_immigration_status_eligible applies this to Vermont's "
        "state-funded route."
    )
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = (
        "https://legislature.vermont.gov/statutes/section/33/019/02092",
        # PDF pages 6, 17
        "https://humanservices.vermont.gov/sites/ahsnew/files/documents/MedicaidPolicy/ImmigrantHealthInsurancePlan/IHIP-Act-48-Rule-adopted-clean.pdf#page=6",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dvha.ihip
        return add(person, period, p.disqualifying_health_coverage) > 0
