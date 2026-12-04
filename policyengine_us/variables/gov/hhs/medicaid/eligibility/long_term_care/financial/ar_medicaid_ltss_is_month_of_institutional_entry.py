from policyengine_us.model_api import *


class ar_medicaid_ltss_is_month_of_institutional_entry(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas applicant is in the calendar month of institutional entry"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Indicator that an Arkansas institutional Medicaid applicant is being "
        "evaluated for the calendar month of entry into the nursing facility. "
        "Under Arkansas Medical Services Policy Manual MS E-502 (Code of AR "
        "Rules Part 1333, p. 168), when both spouses enter a nursing facility, "
        "the $3,000 couple resource standard applies for the month of entry "
        "(unmodeled, failing closed to UNMODELED), while post-entry months—even "
        "for a delayed first application—evaluate each spouse individually "
        "against the $2,000 individual limit. Defaults to True so entry-month "
        "dual-institutional couples fail closed unless callers set False for "
        "delayed first applications in a later month."
    )
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=168"
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return True
