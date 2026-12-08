from policyengine_us.model_api import *


class sd_medicaid_ltss_child_continuously_hospitalized_from_birth(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota child born in a hospital and continuously hospitalized for 30+ days from birth"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a South Dakota unmarried applicant under age 21 was born "
        "in a hospital and continuously hospitalized for 30 or more "
        "consecutive days from the date of birth. Under ARSD 67:46:04:10(2), "
        "67:46:05:42(2), and South Dakota Medicaid State Plan Attachment "
        "2.6-A p. 21, parental and stepparental income and resources are "
        "not deemed available during that confinement, whereas other entry-"
        "month unmarried child applicants under age 21 (ARSD 67:46:04:10(3) "
        "and 67:46:05:42(3)) are subject to unmodeled entry-month parental "
        "deeming and fail closed."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/south-dakota/ARSD-67-46-04-10",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:42",
        "https://dss.sd.gov/docs/medicaid/medicaidstateplan/2_Coverage_And_Eligibility/2.6/Attachment_A_Eligibility_Conditions_and_Requirements.pdf#page=21",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
