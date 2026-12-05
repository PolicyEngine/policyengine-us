from policyengine_us.model_api import *


class nd_medicaid_ltss_nonrecurring_lump_sum_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "North Dakota Medicaid LTSS nonrecurring lump-sum income"
    documentation = (
        "Portion of monthly countable gross income representing nonrecurring "
        "or lump-sum payments excluded from the 5% guardianship/conservatorship "
        "fee deduction base under N.D. Admin. Code § 75-02-02.1-38.1(3)(f)."
    )
    reference = ("https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=79",)
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
