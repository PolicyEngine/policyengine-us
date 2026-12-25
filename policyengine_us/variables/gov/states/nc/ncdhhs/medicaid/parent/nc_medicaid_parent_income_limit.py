from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class nc_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NC/NC-13-0014-MM1.pdf#page=12",
        "https://policies.ncdhhs.gov/wp-content/uploads/ma-3321.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-3321-MAGI-Income-2.pdf",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.medicaid.parent.income_limit
        # The MAF-C/N standard excludes the 5% FPL disregard, which MA-3321
        # lists in its own row. Every parent gets it until North Carolina's
        # adult group opens on December 1, 2023.
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.NC, p, p.amount
        )
