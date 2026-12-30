from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    supplement_medicaid_enrolled,
)


class in_ssp_sapn_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Indiana Supplemental Assistance for Personal Needs"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_5000.pdf#page=2",
        "https://secure.ssa.gov/poms.nsf/lnx/0501401001CHI",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-7-1-1",
        "https://www.ecfr.gov/current/title-20/section-416.212",
    )

    def formula_2002_07_01(person, period, parameters):
        ssi = person("ssi", period)
        is_ssi_recipient = (ssi > 0) | person("receives_ssi", period)
        facility_rate = parameters(period).gov.ssa.ssi.amount.medical_facility
        age = person("age_in_month", period)
        p = parameters(period).gov.states["in"].fssa.ssp
        age_eligible = age >= p.age_threshold
        arrangement = person("ssi_federal_living_arrangement", period)
        in_medicaid_facility = (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        # 405 IAC 7-1-1(a),(c) requires reduced SSI and a payable
        # remainder after rounding to whole dollars.
        budgeted = person("in_ssp_sapn_budgeted_income", period)
        payable = np.floor(p.personal_needs_allowance - budgeted + 0.5) > 0
        candidate = (
            is_ssi_recipient
            & age_eligible
            & in_medicaid_facility
            & (ssi <= facility_rate)
            & ~person("ssi_temporary_institutionalization_applies", period)
            & payable
        )
        return supplement_medicaid_enrolled(person, period, candidate, "IN")
