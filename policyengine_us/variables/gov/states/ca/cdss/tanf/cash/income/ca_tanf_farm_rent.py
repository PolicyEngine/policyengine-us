from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)


class ca_tanf_farm_rent(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs net rent from farmland"
    documentation = (
        "CalWORKs counts positive net farm rent as unearned income only for "
        "a parent or a parent's spouse when the entries identify the case."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=12",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=35",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=36",
    )

    def formula(person, period, parameters):
        rent = max_(person("farm_rent_income", period), 0)
        if not np.any(rent > 0):
            return rent
        # MPP 82-820.3 excludes grown children, grandparents and family friends.
        parent = person("ca_tanf_parent_or_spouse", period)
        return where(income_is_in_case(person, period) & parent, rent, 0)
