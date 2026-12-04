from policyengine_us.model_api import *


class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky minor applicant is in the month of separation from parents"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when the modeled month is the calendar month in which an "
        "unmarried Kentucky minor applicant under age 18 separated from the "
        "parental home into an institution (or an applicable retroactive "
        "month prior to separation), during which parental income and "
        "resources are deemed under 907 KAR 20:040 section 1 and Kentucky "
        "DCBS MS 1820. Defaults to true each month so unmodeled entry-month "
        "parental deeming fails closed; set false for post-separation months "
        "or delayed first applications filed in a later calendar month."
    )
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/040/",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return True
