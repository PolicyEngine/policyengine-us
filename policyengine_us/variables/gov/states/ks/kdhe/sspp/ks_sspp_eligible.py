from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    supplement_medicaid_enrolled,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


class ks_sspp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Kansas SSPP eligible"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://www.kslegislature.gov/b2025_26/laws/039_000_0000_chapter/039_009_0000_article/039_009_0072_section/039_009_0072_k/",
        "https://khap.kdhe.ks.gov/kfmam/policydocs/state%20supplemental%20payment%20program%20policy%20memo.pdf#page=2",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ks.html",
        "https://www.ecfr.gov/current/title-20/section-416.212",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov
        ssi = person("ssi", period)
        receives_ssi = (ssi > 0) | person("receives_ssi", period)
        federal_la = person("ssi_federal_living_arrangement", period)
        in_medical_facility = (
            federal_la == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        )
        age = person("age_in_month", period)
        candidate = (
            receives_ssi
            & in_medical_facility
            & (age >= p.states.ks.kdhe.sspp.eligibility.age_threshold)
            & (ssi <= p.ssa.ssi.amount.medical_facility)
            & ~person("ssi_temporary_institutionalization_applies", period)
        )
        return supplement_medicaid_enrolled(person, period, candidate, "KS")
