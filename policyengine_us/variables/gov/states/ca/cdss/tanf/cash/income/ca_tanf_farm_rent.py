from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._income_counts import (
    income_counts,
)


class ca_tanf_farm_rent(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs net rent from farmland"
    documentation = (
        "CalWORKs counts positive net farm rent as earnings for a parent whom "
        "every child at home names, for the named parent of a half-sibling, for "
        "the one relative in the children's unit, for a parent or a parent's "
        "spouse in a clear case and for a pregnant person without a child."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=35",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=36",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
    )

    def formula(person, period, parameters):
        rent = max_(person("farm_rent_income", period), 0)
        if not np.any(rent > 0):
            return rent
        # MPP 82-820.3 excludes grown children, grandparents and family friends.
        return where(income_counts(person, period, parameters), rent, 0)
