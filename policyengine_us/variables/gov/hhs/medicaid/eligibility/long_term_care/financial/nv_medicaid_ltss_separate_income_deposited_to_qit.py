from policyengine_us.model_api import *


class nv_medicaid_ltss_separate_income_deposited_to_qit(Variable):
    value_type = float
    entity = Person
    label = "Nevada countable separate income deposited to QIT"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Portion of an applicant's valid monthly countable QIT deposit "
        "(earned or unearned under 42 U.S.C. § 1396p(d)(4)(B) and CMS State "
        "Medicaid Manual § 3259.7(C); see "
        "us-nv:medicaid-ltss-qit-earned-income-restriction) in Nevada funded "
        "specifically from the applicant's countable legally separate income "
        "under NRS § 123.130 and NV State Plan Attachment 2.6-A Supplement "
        "14 (excluding exempt separate income such as VA Aid & Attendance "
        "already reported in medicaid_ltss_exempt_unearned_income_deposited_to_qit "
        "or medicaid_ltss_exempt_earned_income_deposited_to_qit). "
        "A nonnegative value (including explicit 0) fixes the exact countable "
        "separate-income portion of the QIT deposit so the remaining deposit "
        "reduces community income. The default -1 means unspecified and "
        "allocates QIT deposits to community income first (failing closed up "
        "to the maximum community capacity consistent with reported earned, "
        "unearned, and non-withdrawal separate totals, excluding countable "
        "trust withdrawals from funding capacity), spilling to separate "
        "income only to the extent the deposit exceeds that maximum community "
        "capacity. Callers whose countable separate income funded the QIT "
        "deposit should supply this input explicitly. A monthly formula "
        "resets this input to -1 in months where it is not explicitly supplied."
    )
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/F-500_-_Treatment_of_Trusts.pdf#page=5",
        "https://www.leg.state.nv.us/NRS/NRS-123.html#NRS123Sec130",
        "https://www.nevadamedicaid.nv.gov/uploadedFiles/dhcfpnvgov/content/Resources/AdminSupport/Manuals/MSP/Sec2/Section2-6AttachmentASupplement14.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month QIT attribution from carrying into later months.
        return -1
