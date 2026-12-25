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
    )

    def formula_2002_07_01(person, period, parameters):
        # IC 12-15-32-6.5: must be "a recipient of assistance under the federal SSI program"
        is_ssi_recipient = (person("ssi_before_combined_limit", period) > 0) | person(
            "receives_ssi", period
        )
        age = person("age", period.this_year)
        p = parameters(period).gov.states["in"].fssa.ssp
        age_eligible = age >= p.age_threshold
        arrangement = person("ssi_state_supplement_living_arrangement", period)
        in_medicaid_facility = (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        candidate = is_ssi_recipient & age_eligible & in_medicaid_facility
        return supplement_medicaid_enrolled(person, period, candidate, "IN")
