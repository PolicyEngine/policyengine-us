from policyengine_us.model_api import *


class ky_medicaid_ltss_is_month_of_institutional_separation(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky married applicant is in the month of separation"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that a married Kentucky institutional Medicaid applicant "
        "without a community spouse (e.g., spouse is privately paying in "
        "another nursing facility for fewer than 30 days or otherwise not a "
        "42 U.S.C. § 1396r-5(h)(2) community spouse) is in the calendar month "
        "of separation. Under 907 KAR 20:040 § 1(4)(c)-(d), Kentucky requires "
        "couple budgeting in the separation month even when the other spouse "
        "receives no Medicaid (unmodeled, failing closed to UNMODELED). "
        "Defaults to medicaid_ltss_is_initial_eligibility_determination each "
        "month unless explicitly overridden."
    )
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/040/",
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
    )

    def formula(person, period, parameters):
        return person("medicaid_ltss_is_initial_eligibility_determination", period)
