from policyengine_us.model_api import *


class ct_ssp_lives_with_others(Variable):
    value_type = bool
    entity = Person
    label = "Whether the person lives with unrelated persons in the community under Connecticut SSP"
    documentation = (
        "Enter true if the person shares a home with someone other than "
        "a parent, spouse or child, such as a roommate, sister or grandchild. "
        "The model does not infer this. In 2026 this increases the monthly "
        "unearned income disregard from $562 to $629.90. Leave this unset "
        "for a roomer in someone else's home, who keeps the ordinary disregard."
    )
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html"
