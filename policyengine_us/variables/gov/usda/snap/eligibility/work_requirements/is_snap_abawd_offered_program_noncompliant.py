from policyengine_us.model_api import *


class is_snap_abawd_offered_program_noncompliant(Variable):
    value_type = bool
    entity = Person
    label = "does not comply with a SNAP work program or workfare program the State agency offered"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the person does not comply with the requirements of a "
        "program the State agency offered that meets the standards of "
        "7 U.S.C. 2015(o)(2)(B) or (C): a work program, or a workfare "
        "program. While the time limit for able-bodied adults without "
        "dependents is suspended (gov.usda.snap.work_requirements.abawd."
        "time_limit_suspended), such a person stays subject to it. Survey "
        "data do not record a State's offer or the person's response, so "
        "this defaults to false."
    )
    reference = (
        # PDF pages 11-12
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=11",
        "https://www.law.cornell.edu/uscode/text/7/2015#o_2",
    )
