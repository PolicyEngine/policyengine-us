from policyengine_us.model_api import *


class nc_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "North Carolina Work First dependent child"
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1",
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=12",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf109.pdf#page=1",
    )
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility
        age = person("age", period)
        # Use secondary school attendance as a proxy for expected graduation
        # by the 19th birthday. The extension applies to ongoing cases.
        student = person("is_in_secondary_school", period)
        enrolled = person.spm_unit("is_tanf_enrolled", period, options=[ADD]) > 0
        return (age < p.age_limit) | ((age < p.student_age_limit) & student & enrolled)
