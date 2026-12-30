from policyengine_us.model_api import *


class ks_ccap_countable_child_support(Variable):
    value_type = float
    entity = Person
    label = "Child support in the Kansas CCAP monthly budget"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Enter the countable child support for the intended recipient in this "
        "budget month. Use the three-month average, verified projection, or "
        "monthly equivalent of intermittent payments averaged over their "
        "intended coverage period (e.g., $1,200 covering six months enters as "
        "$200/month) under KEESM 7124.1. Exclude exempt support assigned to "
        "DCF and exempt lump sums. Enter an explicit 0 in the month support "
        "ends so an earlier monthly entry does not carry forward. The annual "
        "child_support_received input does not determine this amount."
    )
    reference = (
        "https://content.dcf.ks.gov/ees/KEESM/Robo07-21/Robo_07_01_21/keesm6220.htm#4",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm6410.htm#11",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7124.htm",
    )
