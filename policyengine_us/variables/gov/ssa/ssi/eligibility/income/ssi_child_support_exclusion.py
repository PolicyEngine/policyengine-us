from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ssi_child_support_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Share of a child's support payments that SSI leaves out"
    unit = USD
    definition_period = MONTH
    documentation = (
        "One-third of the support that a child living with a parent or "
        "another caretaker receives from an absent parent. For a student "
        "aged 18 to 21, identify the absent payment or name both parents "
        "with one outside the household. To show the student does not head "
        "the home, link a parent at home by ID, show that someone at home "
        "claims the student on their return, or name another household head. "
        "The year entered at 17 retains "
        "the existing age transition. "
        "ssi_unearned_income still holds the full amount, because an "
        "ineligible child's income in a deeming computation keeps it (POMS "
        "SI 00830.420 B.1)."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(11)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1856",
        "https://www.ecfr.gov/current/title-20/section-416.1866",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830420",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi.income.exclusions
        household = person.household
        # 416.1856: a child is under 18, or under 22 and a student regularly
        # attending school, and neither married nor the head of a household.
        # Full-time attendance is the model's proxy for regular attendance.
        # NOTE: is_child, by the yearly age, decides who gets a parent's
        # deemed income. Someone aged 18 by that age gets none, not even in a
        # month at 17, so that month keeps the full amount too.
        age = person("age_in_month", period)
        is_child = person("is_child", period)
        minor = is_child & (age < 18)
        # NOTE: the model takes a 17-year-old for a student unless somebody
        # enters that the person isn't one, and it can't tell that guess from an
        # entry. So a month at 18 in the year entered with age 17 keeps the full
        # amount.
        student = (
            person("is_full_time_student", period)
            & ~is_child
            & (age >= 18)
            & (age < p.blind_or_disabled_working_student.age_limit)
        )
        parent_1, parent_2 = co_resident_parent_indices(person, period)
        # For unspecified payments keep the parent-link evidence of absence.
        support = max_(person("ssi_child_support_income", period), 0)
        resident = np.clip(
            person("child_support_from_resident_parent", period), 0, support
        )
        absent = np.clip(
            person("child_support_from_absent_parent", period), 0, support - resident
        )
        parent_1_id = person("parent_1_id", period.this_year)
        parent_2_id = person("parent_2_id", period.this_year)
        both_named = (
            (parent_1_id != 0) & (parent_2_id != 0) & (parent_1_id != parent_2_id)
        )
        absent_link = both_named & ((parent_1 < 0) | (parent_2 < 0))
        # 416.1866(a): someone who lives with a parent is ordinarily not the
        # head of a household. A parent's id shows that, or the tax return of
        # someone at home who claims the child. Without either, the full
        # amount counts, as for the son in "his own apartment" in POMS SI
        # 00830.420 C.2.
        household_id = household.reference_entity.members_entity_id
        head_household = person.tax_unit.max(
            where(person("is_tax_unit_head", period), household_id, -1)
        )
        claimed_at_home = person("is_tax_unit_dependent", period) & (
            head_household == household_id
        )
        head = person("is_household_head", period)
        at_home = (parent_1 >= 0) | (parent_2 >= 0) | claimed_at_home
        # An older housemate alone establishes a caretaker only for a minor.
        caretaker = household.any(head) | (minor & (age < household.max(age)))
        child = (minor | student) & ~_ssi_is_married(person, period) & ~head
        # POMS SI 00830.420 B.3.b: a parent in the same household isn't
        # absent, so support from that parent counts in full.
        # Apply the existing household expense proxy only to the unknown
        # balance, without charging explicitly resident payments twice.
        paid = max_(person("child_support_expense", period), 0)
        other_adults = household.sum(~minor) - ~minor
        paid_at_home = household.sum(paid * (other_adults > 0))
        unknown = support - resident - absent
        inferred = max_(unknown - max_(paid_at_home - resident, 0), 0)
        from_absent_parent = (at_home | caretaker) * absent + (
            at_home & (minor | absent_link)
        ) * inferred
        # 416.1124(a): exclusions never bring unearned income below zero.
        unearned = max_(person("ssi_unearned_income", period), 0)
        return child * min_(from_absent_parent * p.child_support_share, unearned)
