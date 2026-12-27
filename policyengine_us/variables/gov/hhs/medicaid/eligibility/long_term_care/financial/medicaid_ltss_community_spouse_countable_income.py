from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse countable monthly income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly countable community income of the applicant's spouse "
        "when a community-property state permits 50%-combined community-"
        "income attribution for initial income eligibility. Under IDAPA "
        "16.03.05.763-.766 (Idaho), a married long-term care applicant "
        "budgeted as an individual (whether with a community spouse or "
        "with a spouse institutionalized elsewhere) who is not "
        "income-eligible under federal attribution may choose the "
        "community-property method for initial income eligibility "
        "(federal spousal-impoverishment resource attribution under "
        "42 USC 1396r-5(c) bars community-property resource splitting for "
        "FSI couples with a community spouse and 42 USC 1396r-5(b)(2) "
        "governs post-eligibility patient liability; for non-FSI married "
        "couples where both spouses are institutionalized and elect "
        "community property under IDAPA 16.03.05.761-.764, community-"
        "property attribution also applies to resources, so callers must "
        "supply each spouse's total countable resources in "
        "medicaid_ltss_individual_countable_resources, supply any "
        "substantiated legally separate resources in "
        "medicaid_ltss_applicant_separate_resources (so separate property "
        "is preserved unsplit while community resources are split 50/50), "
        "and set id_medicaid_ltss_elects_community_property_method=True on "
        "the marital unit when forcing a tie-break election so both spouses' "
        "income and resources are evaluated under the community-property "
        "method), receiving an "
        "equal one-half share of the couple's combined pre-QIT community "
        "income before applying any valid Miller Trust exclusion (IDAPA "
        "16.03.05.872.02) and testing against the 300% SSI special income "
        "limit. Under A.A.C. R9-28-410(C)(1)-(3) and AHCCCS EPM Example "
        "E610B (Arizona), the gross income test combines all attributed "
        "countable income of both spouses after exclusions (do not omit "
        "separate spouse income in Arizona), applies the half-combined "
        "budget first, and falls back to name-on-the-check attribution "
        "only if half-combined exceeds 300% FBR. Under N.M. Admin. Code "
        "§ 8.281.500.17(E) and Approved New Mexico State Plan Supplement "
        "8a (New Mexico), one-half of the couple's actual community income "
        "(earned and unearned, excluding substantiated separate income of "
        "either spouse) is attributed to the applicant when that yields a "
        "lower countable total than name-on-the-check attribution. Under "
        "Nevada State Plan Attachment 2.6-A Supplement 14, "
        "NRS § 123.130, and NV MAM F-110.1(d) / E-210.3 (Nevada), Equal "
        "Division of Income splits only combined countable community income "
        "while preserving legally separate income of either spouse unsplit "
        "(adding spouse separate income actually paid to the applicant via "
        "nv_medicaid_ltss_spouse_income_made_available). In "
        "Idaho, New Mexico, and Nevada, legally separate income of either "
        "spouse is not split and must be excluded from this spouse-income "
        "input (whereas Arizona includes all countable income of the spouse). "
        "Defaults to -1 (not supplied, failing closed to federal "
        "name-on-the-check attribution, except that when both spouses in "
        "an Idaho two-spouse institutional marital unit share a CP "
        "election under IDAPA 16.03.05.761, a spouse who omits this input "
        "still inherits the shared CP budget with their spouse's "
        "community income inferred from the marital unit); supply 0 "
        "explicitly when the spouse has zero countable income for the "
        "applicable state method."
    )
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56",
        "https://healthandwelfare.idaho.gov/services-programs/assisted-care-and-facilities/nursing-home-coverage",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://epm.azahcccs.gov/epmplus/Examples/E610_Examples_for_Calculating_Income_Eligibility_for_ALTCS/B_Gross_Income_Test_Calculation_-_Community_Spouse.htm",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.hsd.state.nm.us/wp-content/uploads/State-Plan-Pages-searchable-031121.pdf#page=176",
        "https://www.nevadamedicaid.nv.gov/uploadedFiles/dhcfpnvgov/content/Resources/AdminSupport/Manuals/MSP/Sec2/Section2-6AttachmentASupplement14.pdf",
        "https://www.leg.state.nv.us/NRS/NRS-123.html#NRS123Sec130",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month disclosure from carrying into later months.
        return -1
