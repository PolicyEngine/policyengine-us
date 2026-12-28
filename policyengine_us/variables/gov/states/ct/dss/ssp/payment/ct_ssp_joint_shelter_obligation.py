from policyengine_us.model_api import *


class ct_ssp_joint_shelter_obligation(Variable):
    value_type = bool
    entity = Person
    label = "Connecticut SSP spouses owe shelter costs jointly with unknown individual shares"
    documentation = (
        "Set on either spouse when the couple lives with others and only "
        "their combined obligation is known. Enter the costs once across "
        "the two spouses."
    )
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm4--treatment-of-assets-standards-and-assistance/4520_05p.doc?rev=bf1a6b3018e149bf96dd3f4f52e5d822"
