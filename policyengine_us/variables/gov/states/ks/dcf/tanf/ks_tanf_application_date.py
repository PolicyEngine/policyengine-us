from policyengine_us.model_api import *


class ks_tanf_application_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Kansas TANF initial grant application date"
    definition_period = MONTH
    documentation = (
        "Enter the effective application date in the first month of a new "
        "grant, including applications filed on the first day. Leave it unset "
        "for ongoing cases and cases exempt from proration under KEESM 7401.2."
    )
    reference = (
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=40",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm7400.htm#7401",
    )
