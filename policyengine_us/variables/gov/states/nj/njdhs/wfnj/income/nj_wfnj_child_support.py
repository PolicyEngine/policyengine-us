from policyengine_us.model_api import *


class nj_wfnj_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support that counts for New Jersey WFNJ"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.8(h)
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=96"
    documentation = (
        "Support is for the child, so support entered on an adult counts even "
        "when that adult is not in the assistance unit. Support entered on a "
        "child who is not in the unit does not."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult = person("age", period.this_year) >= 18
        counts = person("nj_wfnj_unit_member", period) | adult
        return spm_unit.sum(person("child_support_received", period) * counts)
