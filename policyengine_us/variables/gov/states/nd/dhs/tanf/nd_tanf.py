from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


# Amounts are stored in single precision, so an exact dollar can land a few
# storage steps below it. The allowance stays under a cent.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_ERROR = 0.005


def _is_stepparent_or_grown_child(person, period):
    # Stepparents may not deduct support here (400-19-55-30-05), and a parent's
    # grown child isn't in the household (400-19-45-05). Only parent ids show a
    # stepparent or a grown child with their own tax return. A grown dependent
    # shows without ids.
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    left_out_child = person("nd_tanf_is_left_out_child", period)
    is_child = qualifies & ~is_caretaker & ~left_out_child
    # Pregnancy qualifies a caretaker of any age.
    pregnant_caretaker = is_caretaker & person("is_pregnant", period)
    grown = ~qualifies | pregnant_caretaker
    first, second = co_resident_parent_indices(person, year)
    lives_with_parent = (first >= 0) | (second >= 0)
    unlinked_child = is_child & ~lives_with_parent
    is_parent_of_child = linked_child_count(person, year, is_child) > 0
    # Every child's ids name a parent in the home, and none names this person.
    others_are_parents = person.spm_unit.any(is_child) & ~person.spm_unit.any(
        unlinked_child
    )
    separate_grown_child = (
        lives_with_parent
        & person("is_tax_unit_head_or_spouse", year)
        & ~person("is_parent", year)
        & ~person.tax_unit.any(unlinked_child)
    )
    # Neither a caretaker nor a child of the household by age, school or pregnancy,
    # so also a dependent of 18 who isn't entered as a secondary school student.
    grown_dependent = ~is_caretaker & ~qualifies
    # A pregnant woman is a household of her own, also in her parent's home
    # (N.D.A.C. 75-02-01.2-30 and -31(3)). One who files with the parent of a
    # child at home is a stepparent.
    ssi = person("nd_tanf_receives_ssi", period)
    own_household = (
        pregnant_caretaker
        & person("is_adult", year)
        & (person.spm_unit.sum(is_caretaker & ~ssi) == 1)
        & ~person.tax_unit.any(is_parent_of_child)
    )
    left_out = others_are_parents | separate_grown_child | grown_dependent
    return grown & ~is_parent_of_child & ~own_household & left_out


def _support_paid(spm_unit, period):
    # Child or spousal support that a household member pays lowers the income
    # used for the grant, not for the income test (400-19-110-20, step 6).
    person = spm_unit.members
    paid = add(person, period, ["child_support_expense", "alimony_expense"])
    ssi = person("nd_tanf_receives_ssi", period)
    left_out = (
        ssi
        | person("nd_tanf_is_left_out_child", period)
        | _is_stepparent_or_grown_child(person, period)
    )
    return spm_unit.sum(where(left_out, 0, max_(paid, 0)))


def _payment(spm_unit, period, parameters, child_care=0):
    minimum = parameters(period).gov.states.nd.dhs.tanf.benefit.minimum
    standard = spm_unit("nd_tanf_standard_of_need", period)
    income = spm_unit("nd_tanf_countable_income", period).astype(np.float64)
    expenses = _support_paid(spm_unit, period) + child_care
    grant = standard - max_(income - expenses, 0)
    steps = MAX_STORAGE_STEPS * np.spacing(standard).astype(np.float64)
    payment = np.floor(grant + min_(steps, MAX_STORAGE_ERROR))
    return where(payment >= minimum, payment, 0)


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
        # The care cost lowers the income used for the grant, not for the
        # income test, and only when CCAP pays no part of it.
        expenses = max_(spm_unit("nd_tanf_work_child_care_expenses", period), 0)
        no_ccap = spm_unit("nd_ccap", period) <= 0
        return _payment(spm_unit, period, parameters, where(no_ccap, expenses, 0))
