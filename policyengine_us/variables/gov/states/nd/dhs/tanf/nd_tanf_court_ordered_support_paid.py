from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
    entered_amount,
)


class nd_tanf_court_ordered_support_paid(Variable):
    value_type = float
    entity = Person
    label = "Court-ordered support paid for North Dakota TANF"
    documentation = (
        "The part of child_support_expense and alimony_expense this person paid "
        "under a court order this month. Enter an amount for every month of the "
        "year, including zero for months without such payments. Until all twelve "
        "months are answered, or if the answers exceed the year's payments by "
        "more than 50 cents, the usual deduction applies all year: all payments "
        "if the family pays one kind of support, none if it pays both. When "
        "the state deems a stepparent's income, it deducts actual payments "
        "regardless of a court order and ignores this entry."
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_05.htm",
        # N.D.A.C. 75-02-01.2-44(5)(a)
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33",
    )

    def formula(person, period, parameters):
        return person.filled_array(-1)


# Monthly answers rounded to whole dollars can exceed the annual total slightly.
MAX_ROUNDING_CENTS = 50


def deductible_support(person, period, mixed=False, yearly=None):
    """The support that a month's budget deducts.

    A budget in yearly amounts passes the year's payments and gets twelve times
    the month's answer.
    """
    year = period.this_year
    paid = max_(
        person("child_support_expense", year).astype(np.float64)
        + person("alimony_expense", year).astype(np.float64),
        0,
    )
    answers = np.array(
        [
            person("nd_tanf_court_ordered_support_paid", month)
            for month in year.get_subperiods(MONTH)
        ],
        dtype=np.float64,
    )
    # Use one decision for the entire year, separately for each payer.
    reported_cents = np.rint(answers * 100).sum(axis=0)
    complete = np.all(answers >= 0, axis=0) & (
        reported_cents <= np.rint(paid * 100) + MAX_ROUNDING_CENTS
    )
    usual = max_(add(person, period, ["child_support_expense", "alimony_expense"]), 0)
    answer = answers[period.start.month - 1]
    if yearly is not None:
        # Single precision can store a cent amount a trace too low.
        answer = entered_amount(answer.astype(np.float32)) * MONTHS_IN_YEAR
        usual = max_(yearly, 0)
    return where(complete, answer, where(mixed, 0, usual))
