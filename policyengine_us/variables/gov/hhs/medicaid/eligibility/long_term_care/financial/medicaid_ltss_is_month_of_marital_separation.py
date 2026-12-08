from policyengine_us.model_api import *


class medicaid_ltss_is_month_of_marital_separation(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant is in the month of marital separation"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that a married institutional Medicaid LTSS applicant is in "
        "the calendar month in which the spouses ceased living together under "
        "42 CFR § 435.602(a)(2)(iii). Under federal spousal-deeming rules, "
        "spouses who lived together until institutionalization are budgeted as "
        "a couple during the month of separation and individually beginning "
        "the following month, whereas spouses who already stopped living "
        "together in an earlier month are budgeted individually even if both "
        "independently enter institutions in the same later month. Defaults "
        "to medicaid_ltss_is_month_of_institutional_admission when omitted; "
        "set False when spouses ceased living together before the admission "
        "month."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-G/section-435.602",
        "https://www.legis.iowa.gov/docs/iac/rule/441.75.82.pdf",
    )

    def formula(person, period, parameters):
        return person("medicaid_ltss_is_month_of_institutional_admission", period)
