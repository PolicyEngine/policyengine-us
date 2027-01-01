from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class ut_fep_child_support_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support deducted for Utah FEP"
    documentation = (
        "Calculated result, not an input. Deduct the year's child support "
        "only when all adults appear to belong to the case. From 2008 exclude "
        "each SSI recipient's share. From March 2009 an "
        "amount in ut_fep_child_support_paid, zero included, counts for its "
        "month. The other months share the rest of the year's support."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        in_case = spm_unit("ut_fep_all_adults_in_case", period.this_year)
        if period.start.year >= 2008:
            person = spm_unit.members
            allowed = spm_unit.project(in_case) & ~person(
                "ut_fep_left_out_for_ssi", period
            )
            return spm_unit.sum(
                where(allowed, person("child_support_expense", period), 0)
            )
        return where(in_case, add(spm_unit, period, ["child_support_expense"]), 0)

    def formula_2009_03_01(spm_unit, period, parameters):
        return support_cents(spm_unit, period) / 100


def cents(amount):
    """Recover cents only when they reproduce the stored amount exactly."""
    raw = amount.astype(np.float64) * 100
    whole = np.rint(raw)
    return where((whole / 100).astype(amount.dtype) == amount, whole, raw)


def support_cents(spm_unit, period):
    person = spm_unit.members
    in_case = spm_unit("ut_fep_all_adults_in_case", period.this_year)
    # R986-200-205(2)(a) excludes only the SSI recipient's annual share.
    allowed = spm_unit.project(in_case) & ~person("ut_fep_left_out_for_ssi", period)
    entered, share = months_without_entry(person, period)
    paid = cents(person("ut_fep_child_support_paid", period))
    return spm_unit.sum(where(entered, paid, where(allowed, share, 0)))


def months_without_entry(person, period):
    """Return the current month entry mask and the unallocated share in cents.

    The payer's monthly amounts come out of the year's support first, so the
    year never counts more than the larger of the two.
    """
    name = "ut_fep_child_support_paid"
    year = period.this_year
    entered_now = np.zeros(person.count, dtype=bool)
    blank_months = np.zeros(person.count)
    known = np.zeros(person.count)
    for month in year.get_subperiods(MONTH):
        # Read even a blank month so a later branch write invalidates the share.
        paid = person(name, month)
        if not has_input_for_period(person.simulation, name, month):
            blank_months += 1
            continue
        entered = (paid != 0) | ~np.signbit(paid)
        if month == period:
            entered_now = entered
        blank_months += ~entered
        known += where(entered, cents(paid), 0)
    rest = max_(cents(person("child_support_expense", year)) - known, 0)
    share = rest / max_(blank_months, 1)
    return entered_now, share
