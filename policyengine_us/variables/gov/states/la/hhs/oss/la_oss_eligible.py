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
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/J-0000.pdf#page=2",
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/H-800.pdf#page=9",
        "https://secure.ssa.gov/poms.nsf/lnx/0502302010#b",
    )

    def formula(person, period, parameters):
        # Tie eligibility to the same federal SSI living-arrangement enum
        # that triggers the $30 institutional FBR. `is_ssi_eligible` covers
        # the categorical (aged/blind/disabled), resource, and nonfinancial
        # (immigration/residency) gates without imposing the federal income
        # test — which is what we want, since LA OSS also reaches non-SSI
        # LTC residents whose countable income sits above the FBR but below
        # the PNA.
        ssi_eligible = person("is_ssi_eligible", period)
        arrangement = person("ssi_federal_living_arrangement", period)
        in_medical_facility = (
            arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        )
        # POMS SI 02302.010 B.2 lets States that pay a supplement, under
        # Federal or State administration, choose whether to supplement
        # section 1619(a) payments, and B.2.b lists Louisiana among the States
        # that do not. LDH's OSS policy (J-0000, H-800) does not mention
        # section 1619, so a person who is SSI disabled only through section
        # 1619(a) does not qualify.
        section_1619a_only = person(
            "is_ssi_disabled_only_under_section_1619a", period.this_year
        )
        return ssi_eligible & in_medical_facility & ~section_1619a_only
