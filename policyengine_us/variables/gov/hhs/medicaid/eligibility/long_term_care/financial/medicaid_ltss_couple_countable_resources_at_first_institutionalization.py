from policyengine_us.model_api import *


class medicaid_ltss_couple_countable_resources_at_first_institutionalization(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS couple countable resources at first institutionalization"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Trusted historical snapshot for federal-range CSRA states (including "
        "TX, DE, NJ, OH, OR, AL, IN, ID, AZ, TN, NM, SD (ARSD 67:46:07:02; "
        "SDCL § 28-6-17), OK (OAC 317:35-19-21(a)(3)(B)), KY (907 KAR "
        "20:035), AR (AR MS H-200), IA, and SC) of the couple's total "
        "countable resources at the beginning of the first continuous period "
        "of institutionalization (42 USC 1396r-5(c)(1)(A) and (f)(2); for "
        "Iowa, callers supply the federal beginning-of-stay snapshot rather "
        "than the first-of-month snapshot under 441 IAC 75.82(3)(d), see "
        "conflict us-ia:medicaid-ltss-csra-first-of-month-snapshot). The same "
        "snapshot should be supplied in each modeled month; omitting it "
        "defaults to zero and yields the applicable CSRA floor. Washington "
        "instead uses "
        "wa_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization, "
        "measured for the most recent continuous period. The model does not "
        "reconstruct or adjudicate the snapshot."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
