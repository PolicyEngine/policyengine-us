from policyengine_us.model_api import *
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
        "https://ksrevisor.gov/statutes/chapters/ch39/039_009_0072.html",
        "https://khap.kdhe.ks.gov/kfmam/policydocs/state%20supplemental%20payment%20program%20policy%20memo.pdf#page=2",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ks.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov
        ssi = person("ssi", period)
        receives_ssi = (ssi > 0) | person("receives_ssi", period)
        federal_la = person("ssi_federal_living_arrangement", period)
        in_medical_facility = (
            federal_la == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        )
        on_medicaid = person(
            "medicaid_enrolled_for_ssi_state_supplement", period.this_year
        )
        age = person("age", period.this_year)
        return (
            receives_ssi
            & in_medical_facility
            & on_medicaid
            & (age >= p.states.ks.kdhe.sspp.eligibility.age_threshold)
            & (ssi <= p.ssa.ssi.amount.medical_facility)
        )
