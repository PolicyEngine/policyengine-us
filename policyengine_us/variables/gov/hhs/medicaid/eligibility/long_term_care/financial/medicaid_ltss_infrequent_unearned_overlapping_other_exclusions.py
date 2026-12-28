from policyengine_us.model_api import *


class medicaid_ltss_infrequent_unearned_overlapping_other_exclusions(Variable):
    value_type = float
    entity = Person
    label = (
        "Medicaid LTSS infrequent unearned income overlapping non-interest exclusions"
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly portion of medicaid_ltss_infrequent_or_irregular_unearned_income "
        "that is ALSO reported in another non-interest unearned exclusion "
        "(VA Aid & Attendance, federal excluded non-income, state/local "
        "needs-based assistance, MI FIP/RCA, or RI qualifying LTCI) under "
        "SSA POMS SI 00810.410(H.1). Default -1 fails closed by treating "
        "min(infrequent_unearned, other_non_interest_exclusions) as overlapping "
        "so a single excluded grant reported in both fields is never deducted "
        "twice; set to 0 (or the exact overlap) when the person receives a "
        "separate qualifying infrequent/irregular unearned receipt in addition "
        "to those other excluded receipts. A monthly formula resets this input "
        "to -1 in unspecified months."
    )
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0500810410",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1124.htm",
    )

    def formula(person, period, parameters):
        return -1
