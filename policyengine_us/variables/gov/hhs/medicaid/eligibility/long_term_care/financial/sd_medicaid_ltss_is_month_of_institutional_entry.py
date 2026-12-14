from policyengine_us.model_api import *


class sd_medicaid_ltss_is_month_of_institutional_entry(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota modeled month is the calendar month of institutional entry"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when the modeled month is the calendar month in which a South "
        "Dakota unmarried applicant under age 21 entered a hospital, nursing "
        "facility, or intermediate care facility (ARSD 67:46:04:10(3), "
        "67:46:05:42(3), and South Dakota Medicaid State Plan Attachment "
        "2.6-A p. 21). Defaults to true each month so entry-month parental "
        "deeming fails closed when unspecified. Set false for a delayed first "
        "application filed in a subsequent calendar month (where "
        "medicaid_ltss_is_initial_eligibility_determination remains true) or "
        "for post-entry continuing months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/south-dakota/ARSD-67-46-04-10",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:42",
        "https://dss.sd.gov/docs/medicaid/medicaidstateplan/2_Coverage_And_Eligibility/2.6/Attachment_A_Eligibility_Conditions_and_Requirements.pdf#page=21",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return True
