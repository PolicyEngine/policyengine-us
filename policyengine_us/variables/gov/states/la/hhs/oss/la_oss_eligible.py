from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


class la_oss_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Louisiana Optional State Supplement (OSS)"
    definition_period = MONTH
    defined_for = StateCode.LA
    reference = (
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/J-0000.pdf#page=3",
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/H-800.pdf#page=9",
    )

    def formula(person, period, parameters):
        # Tie eligibility to the same federal SSI living-arrangement enum
        # that triggers the $30 institutional FBR. `is_ssi_eligible` covers
        # the categorical (aged/blind/disabled), resource, and nonfinancial
        # (immigration/residency) gates without imposing the federal income
        # test — which is what we want, since LA OSS also reaches non-SSI
        # LTC residents whose gross income sits above the FBR but below
        # the PNA.
        ssi_eligible = person("is_ssi_eligible", period)
        arrangement = person("ssi_federal_living_arrangement", period)
        in_medical_facility = (
            arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        )
        # J-300's list of people the payment is not available to does not
        # name section 1619(a) recipients, so they are not excluded here.
        # POMS SI 02302.010 B.2.b lists Louisiana among the States that do not
        # supplement 1619(a) payments; the model follows the LDH manual
        # (candidate us:ssi-state-supplement-section-1619a-recipients). Their
        # countable earnings exceed the personal care needs allowance, so
        # la_oss is $0 for them either way.
        # J-300 also leaves out SSI recipients who keep their full SSI during a
        # temporary stay.
        temporary = person("ssi_temporary_institutionalization_applies", period)
        return ssi_eligible & in_medical_facility & ~temporary
