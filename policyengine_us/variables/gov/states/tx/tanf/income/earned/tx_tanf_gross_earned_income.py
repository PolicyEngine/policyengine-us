from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def monthly_income(person, period, sources):
    """A person's monthly income from `sources`, in 64-bit.

    A twelfth of a yearly amount loses a fraction of a cent in 32-bit, which can
    carry a family over a limit or keep it at one. Read each yearly amount to the
    cent instead.
    """
    yearly = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        amount = person(source, period.this_year)
        yearly = yearly + np.round(amount.astype(np.float64), 2)
    return yearly / MONTHS_IN_YEAR


def counted_income(person, period, sources):
    """The same without "all income of Supplemental Security Income recipients", which
    § 372.404(17) excludes."""
    receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    return where(receives_ssi, 0, monthly_income(person, period, sources))


# 1 Tex. Admin. Code § 372.404, "adopted to be effective September 1, 2009".
FIRST_MONTH_WITHOUT_PUPILS_WAGES = (2009, 9)


def is_pupil_without_child(person, period):
    """A certified child who is a full-time student (§ 372.404(2)(A)).

    The model takes everybody of 5 to 17 for a full-time student. One entry of
    is_full_time_student sets everybody without an entry to false, so only the
    child's own false says that the child isn't one.
    """
    if (period.start.year, period.start.month) < FIRST_MONTH_WITHOUT_PUPILS_WAGES:
        return person.filled_array(False, dtype=bool)
    year = period.this_year
    name = "is_full_time_student"
    pupil = person(name, year) | (
        person("is_in_k12_school", year) & ~reported(person, name, year)
    )
    # Someone who has a child is tested with rules of their own.
    has_child = (linked_child_count(person, year) > 0) | (
        person("own_children_in_household", year) > 0
    )
    # A child who lives alone has no caretaker, so main's result stays.
    return (
        person("tx_tanf_eligible_child", period)
        & pupil
        & ~has_child
        & (person.spm_unit.nb_persons() > 1)
    )


def income_not_counted(person, period, parameters):
    """Adults disqualified by immigration status, in a home without unsettled income.

    The income of a parent is in tx_tanf_applied_income, and § 372.403 does not list
    other relatives. An adult who may be either has at most one person's budgetary
    needs, so nothing would be left of a parent's income either.
    """
    minor_age = parameters(period).gov.states.tx.tanf.age_threshold.minor_child
    other_adult = (
        ~person("is_citizen_or_legal_immigrant", period.this_year)
        & ~person("tx_tanf_age_eligible_child", period)
        & (person("age_in_month", period) >= minor_age)
    )
    return (
        person("tx_tanf_immigration_disqualified_parent", period)
        | person("tx_tanf_immigration_disqualified_non_parent", period)
        | other_adult
    )


class tx_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF gross earned income"
    documentation = (
        "Earnings before deductions. Zero for a person who receives SSI, for a "
        "parent disqualified by immigration status, whose earnings are in "
        "tx_tanf_applied_income, and for any other adult with such a status. In a "
        "home with tx_tanf_has_unsettled_income, everyone's earnings. From September "
        "2009, both cases exclude certified children who attend school full time "
        "and have no children of their own (§ 372.404(2)(A))."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://www.law.cornell.edu/regulations/texas/1-TAC-372-601",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1320-types-income",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.tx.tanf.income.sources.earned
        not_counted = income_not_counted(person, period, parameters)
        return where(
            is_pupil_without_child(person, period),
            0,
            where(
                person.spm_unit("tx_tanf_has_unsettled_income", period),
                monthly_income(person, period, sources),
                where(not_counted, 0, counted_income(person, period, sources)),
            ),
        )
