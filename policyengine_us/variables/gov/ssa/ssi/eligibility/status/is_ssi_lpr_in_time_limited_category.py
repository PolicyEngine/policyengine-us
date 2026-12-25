from policyengine_us.model_api import *


class is_ssi_lpr_in_time_limited_category(Variable):
    value_type = bool
    entity = Person
    label = "Permanent resident who came as a refugee or in a similar status, for SSI"
    documentation = (
        "Whether a lawful permanent resident was admitted as a refugee, was "
        "granted asylum, had deportation or removal withheld, was granted "
        "status as a Cuban or Haitian entrant, or was admitted as an "
        "Amerasian immigrant or as an Iraqi or Afghan special immigrant, "
        "whom the law treats like refugees. SSI's exception for these groups runs for seven "
        "years from that admission or grant, whatever the person's status is "
        "now (8 USC 1612(a)(2)(A)). immigration_status records only the "
        "present status, so this input carries the earlier one. When it is "
        "true, years_since_us_entry must count from the admission or grant, "
        "not from the green card. SSI reads it only for lawful permanent "
        "residents. SNAP's is_snap_lpr_in_waiting_period_exempt_category "
        "covers a wider list of groups."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.law.cornell.edu/uscode/text/8/1612#a_2_A"
