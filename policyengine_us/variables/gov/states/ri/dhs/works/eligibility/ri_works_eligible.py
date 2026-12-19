from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    is_dependent_child_in_case,
)


class ri_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Rhode Island Works"
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-8.htm",
        # 218-RICR-20-00-2.1.3(B)(1)
        "https://rules.sos.ri.gov/Regulations/part/218-20-00-2",
        "https://dhs.ri.gov/programs-and-services/ri-works-program/eligibility-how-apply",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("ri_works_income_eligible", period)
        resource_eligible = spm_unit("ri_works_resource_eligible", period)
        person = spm_unit.members
        p = parameters(period).gov.states.ri.dhs.works.income
        child = is_dependent_child_in_case(person, period, p.dependent_child_age_limit)
        member = person("ri_works_is_assistance_unit_member", period)
        demographic_eligible = spm_unit.any(
            member & (child | person("is_pregnant", period.this_year))
        )
        return income_eligible & resource_eligible & demographic_eligible
