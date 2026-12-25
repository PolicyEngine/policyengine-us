from policyengine_us.model_api import *


class ks_tanf_is_monthly_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Kansas TANF monthly assistance unit member"
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.KS
    reference = (
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=23",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm9121.htm#9121.1",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm1430.htm#1431",
    )

    def formula(person, period, parameters):
        is_ssi_recipient = (person("ssi", period) > 0) | person("receives_ssi", period)
        notice_date = person("ks_tanf_ssi_exclusion_notice_date", period)
        # KEESM 1431 excludes the mailing and effective dates from the 10 days.
        month_start = np.datetime64(period.start.date)
        can_reduce_grant = month_start - notice_date >= np.timedelta64(11, "D")
        return ~(is_ssi_recipient & can_reduce_grant)
