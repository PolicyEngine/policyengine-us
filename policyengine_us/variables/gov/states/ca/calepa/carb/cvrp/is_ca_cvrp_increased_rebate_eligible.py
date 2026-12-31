from policyengine_us.model_api import *


class is_ca_cvrp_increased_rebate_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Eligible for CVRP increased rebate"
    documentation = (
        "Checks only income eligibility for the increased California Clean Vehicle "
        "Rebate Project (CVRP) rebate, including categorical eligibility through "
        "qualifying programs. This test ignores the program's closure."
    )
    reference = "https://cleanvehiclerebate.org/en/eligibility-guidelines"
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        income = spm_unit("ca_cvrp_countable_income", period)
        fpg_ratio = income / spm_unit("spm_unit_fpg", period)
        p = parameters(period).gov.states.ca.calepa.carb.cvrp.increased_rebate
        income_eligible = fpg_ratio <= p.fpl_limit
        # The guidelines ask which programs the applicant is in. The application month
        # is not an input, so any month counts.
        categorically_eligible = any_month(spm_unit, period, p.categorical_eligibility)
        return income_eligible | categorically_eligible
