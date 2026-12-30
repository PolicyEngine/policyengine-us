from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
    income_is_in_case,
)


class mt_tanf_farm_rent_and_survivor_benefits(Variable):
    value_type = float
    entity = Person
    label = "Montana TANF farm rent and survivors' benefits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    documentation = (
        "Montana counts net farm rent and survivors' benefits other than Social "
        "Security and military benefits for minor children, the head and the spouse. "
        "This applies only in a home with one return where nobody else could be "
        "a child's parent and the spouse could not be a grown child of the head. "
        "A farm rental loss counts as zero."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.402",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=7",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=8",
    )

    def formula(person, period, parameters):
        # A farm rental loss cannot offset other income.
        rent = max_(person("farm_rent_income", period), 0)
        amount = rent + max_(person("survivor_benefits", period), 0)
        if not np.any(amount > 0):
            return amount

        # ARM 37.78.208 includes minor siblings, parents and stepparents.
        # A student of 19 is outside the case under ARM 37.78.103(35).
        age = person("age", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        member = (age < 18) | head | spouse

        # An inferred spouse could be the head's grown child. In that case
        # the return cannot tell us whose income belongs in the case.
        home = person.spm_unit
        head_age = home.max(where(head, age, 0))
        possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
        in_case = income_is_in_case(person, period) & member & ~home.any(possible_child)
        return where(in_case, amount, 0)
