from policyengine_us.model_api import *


class nv_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Eligible Nevada TANF assistance unit member"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6"
    documentation = (
        "Membership for the student and dependent care rules. By default, "
        "use the SPM unit as the assistance unit. Supply false for anyone "
        "who is not eligible to be included in the assistance unit. From "
        "May 2015, a person entered as false cannot make the case eligible."
    )
    default_value = True
