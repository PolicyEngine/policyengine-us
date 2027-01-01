from policyengine_us.model_api import *


class ks_tanf_is_monthly_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Kansas TANF monthly assistance unit member"
    documentation = (
        "Whether this person is in the Kansas TANF assistance unit this month. "
        "The Kansas TANF tests, standard and grant read this variable, not the "
        "yearly ks_tanf_is_assistance_unit_member. A parent, spouse or child "
        "without qualifying status stays out of the grant. SSI excludes a person "
        "in months of receipt. The model doesn't track the notice "
        "Kansas mails before it reduces or closes an ongoing case (KEESM 1431 "
        "and 9121.1), which can delay the change."
    )
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.KS
    reference = (
        # PDF pages 23 and 34. K.A.R. 30-4-61 and 30-4-110(c)(2)
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=23",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm#4113",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm7110.htm#7110",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6500.htm#6510",
    )

    def formula(person, period, parameters):
        # KEESM 4113 leaves SSI recipients out of the plan, and KEESM 7110
        # budgets by calendar month. Reported receipt covers people the model
        # computes as $0.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        excluded = person("ks_tanf_excluded_for_immigration_status", period.this_year)
        return ~receives_ssi & ~excluded


def income_counts(person, period):
    """KEESM 4113 and 6510 count income of people excluded by status, except SSI recipients."""
    member = person("ks_tanf_is_monthly_assistance_unit_member", period)
    excluded = person("ks_tanf_excluded_for_immigration_status", period.this_year)
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    return (member | excluded) & ~receives_ssi
