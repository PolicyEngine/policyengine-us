from policyengine_us.model_api import *


class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky minor applicant is in the month of separation from parents"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when the modeled month is the calendar month in which an "
        "unmarried Kentucky minor applicant under age 18 separated from the "
        "parental home into an institution (or an applicable retroactive "
        "month prior to separation), during which parental income and "
        "resources are deemed under 907 KAR 20:040 section 1 and Kentucky "
        "DCBS MS 1820 (failing closed to UNMODELED regardless of "
        "medicaid_ltss_is_initial_eligibility_determination). Defaults to "
        "medicaid_ltss_is_initial_eligibility_determination each month so "
        "initial separation-month minor admissions fail closed unless set "
        "False for delayed first applications, while continuing months "
        "default False unless explicitly set True."
    )
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/040/",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months and
        # defaults initial months True / continuing months False unless set.
        return person("medicaid_ltss_is_initial_eligibility_determination", period)
