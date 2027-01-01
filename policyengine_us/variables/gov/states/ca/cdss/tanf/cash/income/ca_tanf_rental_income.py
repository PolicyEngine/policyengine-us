from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ca_tanf_rental_income(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs rent from property"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # MPP 44-101(e)(2)(B), 44-111.22, 44-113.1, 44-113.212 and 44-133.1
        # PDF pages 11, 19, 35, 38, 48
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11",
        # MPP 82-820.3 and 82-828.21
        # PDF pages 16, 19
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
    )

    def formula(person, period, parameters):
        # Rental income is already net. MPP 44-113.212 floors a loss at zero.
        rent = max_(person("rental_income", period), 0)
        if not np.any(rent > 0):
            return rent
        # MPP 82-820.3: the unit has the child, the siblings and their parents.
        # Another relative's rent doesn't count, nor a child's own (44-111.22).
        # A nonparent caretaker's does if they join the unit (82-828.21 and 44-133.1).
        # Membership leaves out one who doesn't.
        in_case = income_is_in_case(person, period) & person(
            "ca_tanf_parent_or_spouse", period
        )
        # A parent whom every child at home names is in the unit too with a
        # tax return of their own or with children far apart in age.
        child = person("age", period) < 18
        children = person.household.sum(child)
        together = person.spm_unit.sum(child) == children
        named = linked_child_count(person, period, child) == children
        caretaker = person("ca_tanf_nonparent_caretaker", period)
        counts = in_case | caretaker | (named & together & (children > 0))
        return where(counts, rent, 0)
