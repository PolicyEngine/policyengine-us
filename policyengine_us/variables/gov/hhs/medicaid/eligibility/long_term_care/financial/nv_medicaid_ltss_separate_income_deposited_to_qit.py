from policyengine_us.model_api import *


class nv_medicaid_ltss_separate_income_deposited_to_qit(Variable):
    value_type = float
    entity = Person
    label = "Nevada separate unearned income deposited to QIT"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Portion of an applicant's valid monthly unearned QIT deposit in "
        "Nevada (NV MAM F-520.6(a)(2), F-530) funded specifically from the "
        "applicant's legally separate property income under NRS § 123.130 "
        "and NV State Plan Attachment 2.6-A Supplement 14. When an applicant "
        "receives both legally separate unearned income and community "
        "unearned income and deposits unearned income into a QIT, any amount "
        "explicitly reported here reduces applicant separate income first; "
        "any remaining unearned QIT deposit reduces community unearned income "
        "first (falling back to separate income only to the extent the "
        "deposit exceeds community unearned income). Defaults to 0."
    )
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/F-500_-_Treatment_of_Trusts.pdf#page=5",
        "https://www.leg.state.nv.us/NRS/NRS-123.html#NRS123Sec130",
        "https://dhcfp.nv.gov/uploadedFiles/dhcfpnvgov/content/Resources/AdminSupport/Manuals/MSP/Sec2/Section2-6AttachmentASupplement14.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month QIT attribution from carrying into later months.
        return 0
