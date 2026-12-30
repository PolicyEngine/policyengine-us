from policyengine_us.model_api import *


class me_ssp_spousal_living_allowance_conditions_met(Variable):
    value_type = bool
    entity = Person
    label = "Maine SSP at-home spouse meeting placement and application requirements"
    definition_period = MONTH
    defined_for = StateCode.ME
    documentation = (
        "The spouse living at home has an actual or deemed application and "
        "their legal spouse receives Medicaid help with adult family care, "
        "cost reimbursed boarding home or residential care facility costs. "
        "Enter beginning with the later of the application month and the first "
        "full month of the placement. The at-home spouse has Medicaid or meets "
        "the citizenship, residency and Social Security number requirements."
    )
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-12/section-144-332-12-5/",
    )
