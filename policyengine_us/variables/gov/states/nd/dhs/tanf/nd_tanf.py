from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
    entered_amount,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_income_eligible import (
    family_budgets,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_unsettled_child_support import (
    family_unsettled_support,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.nd_tanf_court_ordered_support_paid import (
    deductible_support,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.nd_tanf_work_child_care_expenses import (
    deductible_child_care,
    stepparent_pays_child_care,
)


# Amounts are stored in single precision, so an exact dollar can land a few
# storage steps below it. The allowance stays under a cent.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_ERROR = 0.005


def _household_is_known(spm_unit, period, parameters):
    # Only the TANF household deducts support here, not a stepparent, a partner or
    # a grown child (400-19-55-30-05 and 400-19-45-05). Where two caretakers live
    # with a child, ids or entries have to show who they are. Otherwise the model
    # deducts nothing.
    person = spm_unit.members
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    is_child = qualifies & ~is_caretaker
    is_caretaker = is_caretaker & ~person("nd_tanf_is_outside_household", period)
    # An SSI recipient has no part in a case without a child.
    ssi = person("nd_tanf_receives_ssi", period)
    caretaker = is_caretaker & (spm_unit.project(spm_unit.any(is_child)) | ~ssi)
    count = spm_unit.sum(caretaker)
    # Beside a stepparent, who isn't the parent of an eligible child, the other one is
    # the only caretaker in the grant. Somebody on SSI stays out whoever the parents
    # are. A missing id leaves nothing open for them.
    parent = caretaker & ~person("nd_tanf_is_stepparent", period)
    unknown = parent & ~ssi & ~person("nd_tanf_is_known_parent", period)
    with_child = (spm_unit.sum(parent) == 1) | ((count > 1) & ~spm_unit.any(unknown))
    # Without a child: a pregnant woman, alone or with the husband who shares her
    # return, from the month of pregnancy that the state pays for (400-19-45-30).
    p = parameters(period).gov.states.nd.dhs.tanf.pregnancy
    month_counts = person("current_pregnancy_month", period) >= p.minimum_month
    pregnant = caretaker & person("is_pregnant", period) & month_counts
    share_return = caretaker & (person.tax_unit.sum(caretaker) == 2)
    couple = (count == 2) & spm_unit.any(share_return)
    without_child = spm_unit.any(pregnant) & ((count == 1) | couple)
    known = where(spm_unit.any(is_child), with_child, without_child)
    unapproved = person("nd_tanf_is_unapproved_minor_caretaker", period)
    return known & ~spm_unit.any(unapproved)


def _support_paid(spm_unit, period, parameters, separate=False):
    # Child or spousal support that a household member pays lowers the income
    # used for the grant, not for the income test (400-19-110-20, step 6).
    person = spm_unit.members
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    excluded_family = person("nd_tanf_family_resources_ineligible", period)
    left_out = (
        excluded_family
        | person("nd_tanf_receives_ssi", period)
        | person("nd_tanf_is_left_out_child", period)
        # nd_tanf_stepparent_income takes off what a stepparent pays.
        | person("nd_tanf_is_stepparent", period)
        # The parents' combined surplus already deducts their support.
        | person("nd_tanf_is_minor_caretakers_parent", period)
        | person("nd_tanf_is_outside_household", period)
        # A grown dependent isn't in the household, nor is a dependent of 18 who
        # isn't entered as a secondary school student.
        | (~is_caretaker & ~qualifies)
    )
    # For mixed payments, deduct only amounts explicitly reported as ordered.
    child_support = person("child_support_expense", period.this_year)
    alimony = person("alimony_expense", period.this_year)
    pays_both = spm_unit.any(~excluded_family & (child_support > 0)) & spm_unit.any(
        ~excluded_family & (alimony > 0)
    )
    mixed = spm_unit.project(pays_both)
    if separate:
        # Each family's own budget runs in yearly amounts.
        yearly = entered_amount(child_support) + entered_amount(alimony)
        paid = deductible_support(person, period, mixed, yearly)
        unsettled = family_unsettled_support(spm_unit, period)
    else:
        paid = deductible_support(person, period, mixed)
        unsettled = spm_unit("nd_tanf_unsettled_child_support", period)
    deductible = _household_is_known(spm_unit, period, parameters) & (unsettled <= 0)
    return spm_unit.sum(where(left_out, 0, paid)) * deductible


def _payment(spm_unit, period, parameters, child_care=0):
    minimum = parameters(period).gov.states.nd.dhs.tanf.benefit.minimum
    standard = spm_unit("nd_tanf_standard_of_need", period)
    income = spm_unit("nd_tanf_countable_income", period).astype(np.float64)
    expenses = _support_paid(spm_unit, period, parameters) + child_care
    grant = standard - max_(income - expenses, 0)
    steps = MAX_STORAGE_STEPS * np.spacing(standard).astype(np.float64)
    payment = np.floor(grant + min_(steps, MAX_STORAGE_ERROR))
    # Section 43 applies to each family whose standard is included.
    person = spm_unit.members
    heads = person("nd_tanf_is_separate_family_head", period.this_year)
    split = spm_unit.sum(heads) > 1
    combined = where(payment >= minimum, payment, 0)
    if not np.any(split):
        return combined
    # A split requires zero unallocated child care for the whole year.
    # Apply deductions only after the family passes its own income test.
    tax = person.tax_unit.reference_entity
    need, gross, passes = family_budgets(person, period, parameters)
    paid = tax.project(_support_paid(tax, period, parameters, separate=True))
    # Rounding first keeps a whole dollar that a sum of cents misses by a trace.
    grant = np.floor(np.round((need - max_(gross - paid, 0)) / MONTHS_IN_YEAR, 6))
    separate = spm_unit.sum(where(passes & (grant >= minimum), grant, 0))
    return where(split, separate, combined)


class nd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota Temporary Assistance for Needy Families"
    unit = USD
    definition_period = MONTH
    reference = (
        # N.D.A.C. 75-02-01.2-42, -43, -51(2)(g) and -53, PDF pages 31, 37, 39
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=31",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_20.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_05.htm",
    )
    defined_for = "nd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        return _payment(spm_unit, period, parameters)

    def formula_2026_04_01(spm_unit, period, parameters):
        # The care cost lowers the income used for the grant, not for the income test.
        # What a stepparent pays is off already, in nd_tanf_stepparent_income.
        person = spm_unit.members
        stepparent_pays = stepparent_pays_child_care(
            person,
            period,
            person("nd_tanf_is_stepparent", period),
            person("nd_tanf_is_outside_household", period),
        )
        expenses = where(
            spm_unit.any(stepparent_pays), 0, deductible_child_care(spm_unit, period)
        )
        return _payment(spm_unit, period, parameters, expenses)
