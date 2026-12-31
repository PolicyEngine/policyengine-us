from policyengine_us.model_api import *


class is_complying_with_tanf_work_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Subject to and complying with TANF work requirements"
    documentation = (
        "Whether this person is subject to and complying with the work "
        "requirements of the Temporary Assistance for Needy Families "
        "(TANF) program under title IV of the Social Security Act. "
        "This is an input variable that the data layer may not yet "
        "populate; see PolicyEngine/microcosm#248. False is also the value "
        "of a blank answer, so enter is_tanf_work_requirement_noncompliant "
        "for a person who does not comply."
    )
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(iii)"
