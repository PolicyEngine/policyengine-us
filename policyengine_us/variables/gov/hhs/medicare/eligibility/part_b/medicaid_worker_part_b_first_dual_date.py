from policyengine_us.model_api import *


class medicaid_worker_part_b_first_dual_date(Variable):
    value_type = date
    entity = Person
    label = "First date meeting both worker Medicaid and Medicare Part B conditions"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-407.47#p-407.47(d)",
        "https://uscode.house.gov/us/usc/t42/s1395v/#h",
        "https://secure.ssa.gov/poms.nsf/lnx/0600815018",
    )
    documentation = "For a new other-group buy-in under 42 CFR 407.47(d), report the first date of concurrent Medicaid and Part B eligibility for this spell. Carry the date into the next year for a late-year start. Omit for continuing buy-in or an unknown start. The first observed purchase in a simulation need not be the date of initial eligibility."
