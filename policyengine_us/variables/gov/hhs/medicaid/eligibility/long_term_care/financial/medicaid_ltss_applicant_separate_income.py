from policyengine_us.model_api import *


class medicaid_ltss_applicant_separate_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS applicant legally separate monthly income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly gross countable income of a married institutional "
        "applicant that is substantiated legally separate income (not "
        "community property) included within the applicant's pre-QIT "
        "gross countable income (before subtracting qualified income "
        "trust deposits). Under IDAPA 16.03.05.764 (Idaho), N.M. Admin. "
        "Code § 8.281.500.17(E) / Approved New Mexico State Plan "
        "Supplement 8a p. 176 (New Mexico), and Approved Nevada State Plan "
        "Supplement 14 / NRS 123.130 (Nevada), each spouse retains their own "
        "separate income and only the couple's community income is split "
        "50/50 under the community-property / equal-division methodology. "
        "Defaults to zero (presuming income acquired during marriage is "
        "community property unless rebutted)."
    )
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56",
        "https://healthandwelfare.idaho.gov/services-programs/assisted-care-and-facilities/nursing-home-coverage",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.hsd.state.nm.us/wp-content/uploads/State-Plan-Pages-searchable-031121.pdf#page=176",
        "https://www.nevadamedicaid.nv.gov/uploadedFiles/dhcfpnvgov/content/Resources/AdminSupport/Manuals/MSP/Sec2/Section2-6AttachmentASupplement14.pdf",
        "https://www.leg.state.nv.us/NRS/NRS-123.html#NRS123Sec130",
    )

    def formula(person, period, parameters):
        return 0
