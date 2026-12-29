from policyengine_us.model_api import *


class or_tanf_qualifies_for_higher_resource_limit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF need group qualifies for the higher historical resource limit"
    definition_period = MONTH
    documentation = (
        "From October 2017 through December 2022, set this monthly input to true "
        "for a continuing need group with a parent or caretaker relative receiving "
        "TANF and no JOBS participant serving a current disqualification. Through "
        "December 2017, also exclude groups with a JOBS participant receiving "
        "TANF who is not progressing in an activity of an open JOBS case plan. "
        "The input defaults to false for new applicants and groups with unknown status."
    )
    # PDF pages 5, 7, 9, 11, 13
    reference = (
        "https://ch461rules.odhs.oregon.gov/historical/461-160-0015_history.pdf#page=5"
    )
