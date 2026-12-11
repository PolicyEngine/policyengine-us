from policyengine_us.model_api import *


class ks_tanf_ssi_exclusion_notice_date(Variable):
    value_type = date
    entity = Person
    label = "Mailing date of the Kansas TANF SSI exclusion notice"
    documentation = (
        "Supply the mailing date in each modeled month affected by the notice "
        "for an ongoing case that requires timely notice. When no date is "
        "supplied, the model applies the SSI exclusion in the receipt month."
    )
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/current/keesm1430.htm#1431"
