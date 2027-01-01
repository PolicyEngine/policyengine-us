from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)


class ca_tanf_rental_income(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs rent from property"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # MPP 44-101(e)(2)(B), 44-113.1 and 44-113.212
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=35",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=38",
    )

    def formula(person, period, parameters):
        # Rental income is already net. MPP 44-113.212 floors a loss at zero.
        rent = max_(person("rental_income", period), 0)
        if not np.any(rent > 0):
            return rent
        return where(income_is_in_case(person, period), rent, 0)
