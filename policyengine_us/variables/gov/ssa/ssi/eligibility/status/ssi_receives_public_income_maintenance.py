from policyengine_us.model_api import *


class ssi_receives_public_income_maintenance(Variable):
    value_type = bool
    entity = Person
    label = "Receives public income-maintenance payments for SSI purposes"
    documentation = (
        "Whether this person receives one of the public income-maintenance "
        "payments listed in 20 CFR 416.1142(a), such as TANF, need-based "
        "State or local assistance, or SNAP starting with October 2024 "
        "(effective September 30, 2024). Enter true for each parent in "
        "the SNAP or TANF household. Under 20 CFR 416.1161(a)(2), SSI "
        "deems no income from an ineligible spouse with this entry or "
        "from parents if every co-resident parent whose income would be "
        "deemed has this entry. Deeming stays unchanged for anyone with "
        "receives_veterans_pension or a positive veterans_benefits amount. SSI "
        "makes no ineligible-child allocation for a child who receives them "
        "(416.1163(b)). A child in a TANF grant held down by a family cap "
        "is not treated as receiving TANF (POMS SI 01320.410). This input "
        "is not derived from modeled benefits: SNAP counts SSI as income, "
        "so deriving it from modeled SNAP would make SSI depend on itself. "
        "For allocations, a positive Oklahoma TANF amount entered for a "
        "one-person SPM unit also counts in Oklahoma. In larger units, "
        "enter this flag for each child receiving the grant. For aid in part "
        "of the year, enter the months in ssi_public_income_maintenance_in_month."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1142#p-416.1142(a)(1)",
        "https://www.ecfr.gov/current/title-20/section-416.1161#p-416.1161(a)(2)",
        "https://www.ecfr.gov/current/title-20/section-416.1163#p-416.1163(b)",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320141",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320410",
    )
