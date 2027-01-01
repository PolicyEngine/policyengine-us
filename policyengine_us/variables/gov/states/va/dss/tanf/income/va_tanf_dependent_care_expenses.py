from policyengine_core.holders.helpers import (
    _drop_calculated_overlapping,
    _store_input,
    get_input_branch,
    get_stored_input,
)
from policyengine_us.model_api import *


def set_annual_bills(holder, period, array):
    # A month can contain entries for just some recipients. Allocate each
    # person's annual balance only over their own unreported months.
    annual = holder._to_array(array, validate_nan=True).astype(np.float64)
    branch = get_input_branch(holder)
    remaining = annual.copy()
    blanks = np.zeros_like(annual)
    bills = {}
    for month in period.get_subperiods(MONTH):
        reported = get_stored_input(holder, month, branch)
        if reported is None:
            reported = np.full_like(annual, -1)
        bills[month] = reported
        remaining -= max_(reported, 0)
        blanks += reported < 0
    share = where((annual >= 0) & (remaining >= 0), remaining / max_(blanks, 1), -1)
    for month, reported in bills.items():
        _store_input(holder, month, where(reported >= 0, reported, share), branch)
    _drop_calculated_overlapping(holder, period, branch)


class va_tanf_dependent_care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Virginia TANF monthly expenses for this care recipient"
    unit = USD
    definition_period = MONTH
    default_value = -1
    set_input = set_annual_bills
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=55"
    documentation = (
        "Enter the recipient's qualifying out-of-pocket expenses for the "
        "budget month, including zero if none. Leave unset to use the "
        "household's existing care expense inputs. A yearly recipient amount "
        "is spread over the year. A yearly -1 leaves missing bills blank. "
        "One missing child bill can be recovered from the annual total. "
        "For several blanks, enter each bill to locate the costs. Specify "
        "va_tanf_dependent_care_payer_id when workers have different hours. "
        "Also include all child costs in childcare_expenses, since the "
        "pooled deduction uses only that total for children. A child "
        "claimed elsewhere can count with known payer hours if you enter "
        "each child's costs or the child is the only one in the home. "
        "Only care for children in the assistance unit counts, so if a "
        "child receiving SSI also needs care, enter each child's bills."
    )

    def formula(person, period, parameters):
        # A reported zero (or payment) describes only its own month.
        return np.full(person.count, -1.0)
