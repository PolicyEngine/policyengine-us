from policyengine_us.model_api import *


class ar_medicaid_ltss_is_month_of_institutional_entry(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas applicant is in the calendar month of institutional entry"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that an Arkansas institutional Medicaid applicant is being "
        "evaluated for the calendar month of entry or reentry into the nursing "
        "facility. Under Arkansas Medical Services Policy Manual MS E-502 "
        "(Code of AR Rules Part 1333, p. 168) and MS H-490 (p. 316, permitting "
        "reinstatement after reentry without a new application), when both "
        "spouses enter or reenter a nursing facility in the evaluated month, "
        "the $3,000 couple resource standard applies for the month of entry "
        "(unmodeled, failing closed to UNMODELED regardless of "
        "medicaid_ltss_is_initial_eligibility_determination), while post-entry "
        "months evaluate each spouse individually against the $2,000 individual "
        "limit. Defaults to medicaid_ltss_is_initial_eligibility_determination "
        "each month so initial applications fail closed unless set False for "
        "delayed first applications, while continuing months default False "
        "unless explicitly set True for MS H-490 reentry months."
    )
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=168",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=316",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months and
        # defaults initial months True / continuing months False unless set.
        return person("medicaid_ltss_is_initial_eligibility_determination", period)
