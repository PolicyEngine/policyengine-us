from policyengine_us.model_api import *


class de_tanf_dependent_child_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF unit has an eligible dependent child"
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=37"
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        if has_input_for_period(simulation, "is_demographic_tanf_eligible", period):
            return spm_unit("is_demographic_tanf_eligible", period)
        if has_input_for_period(
            simulation, "is_person_demographic_tanf_eligible", period
        ):
            return spm_unit.any(
                spm_unit.members("is_person_demographic_tanf_eligible", period)
            )

        age = spm_unit.members("age", period.this_year)
        is_student = spm_unit.members("is_in_secondary_school", period)
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        return spm_unit.any(age < where(is_student, limit.student, limit.non_student))
