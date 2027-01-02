from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
)


def student_income_exempt(person, period, age, p):
    # Manual 429.2 covers students listed as dependents of the head of
    # household. The model accepts any resident taxpayer who claims the student.
    claimed = person("claimed_as_dependent_on_another_return", period)
    dependent = person("is_tax_unit_dependent", period)
    possible_claimant = ~claimed & ~dependent & (age >= p.earned_income_min_age)
    first, second = co_resident_parent_indices(person, period)
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    claim = "medicaid_claiming_tax_unit_id"
    residence = "lives_with_claiming_taxpayer"
    claimant = person(claim, period)
    returns = person.tax_unit("tax_unit_id", period)
    return_at_home = np.zeros(person.count, dtype=bool)
    parent_at_home = np.zeros(person.count, dtype=bool)
    eligible_parent = np.zeros(person.count, dtype=bool)
    older_adult = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        present = member >= 0
        return_at_home |= (
            present & possible_claimant[member] & (returns[member] == claimant)
        )
        parent = present & ((first == member) | (second == member))
        parent_at_home |= parent
        eligible_parent |= parent & possible_claimant[member]
        older_adult |= (
            present & possible_claimant[member] & (age[member] >= age + PARENT_AGE_GAP)
        )
    # Infer a parent only if neither is present and a parent slot is open.
    inferred = eligible_parent | (~parent_at_home & ~both_named & older_adult)
    claimant_at_home = where(
        reported(person, claim, period) & (claimant != 0),
        return_at_home,
        where(reported(person, residence, period), person(residence, period), inferred),
    )
    return (
        person("is_full_time_college_student", period)
        & (dependent | (claimed & claimant_at_home))
        & (age < p.student_income_exclusion_age)
    )


class de_liheap_countable_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Delaware LIHEAP countable income of a person before payroll deductions"
    defined_for = StateCode.DE
    reference = (
        # PDF pages 5-7
        "https://liheapch.acf.gov/docs/2026/state-plans/DE_Plan_2026.pdf#page=5",
        # Historical manual sections 416, 418, 419 and 429.2.
        # PDF pages 33,35-38,41-42
        "https://bidcondocs.delaware.gov/HSS/HSS_15027Liheap_MAN.pdf#page=33",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dhss.liheap.income
        age = person("age", period)
        earned = add(person, period, p.sources.earned)
        # Manual 419.1 groups railroad retirement with Social Security benefits,
        # and plan 1.9 nets health deductions from them. Both sit in both
        # unearned lists, so Part B nets once against their sum.
        benefits = add(person, period, ["social_security", "railroad_benefits"])
        part_b = person("medicare_part_b_premium", period)
        benefit_adjustment = max_(benefits - max_(part_b, 0), 0) - benefits
        adult_income = earned + add(person, period, p.sources.unearned)
        # Manual 418 excludes minors' income except child support and Social
        # Security benefits, which 419.1 defines to include SSI and railroad
        # retirement.
        minor_income = add(person, period, p.sources.minor_unearned)
        income = (
            where(age >= p.earned_income_min_age, adult_income, minor_income)
            + benefit_adjustment
        )
        student_exempt = student_income_exempt(person, period, age, p)
        # add() aggregates monthly SSI over the year. Net business income is
        # used without another expense deduction, and this person amount has no
        # floor: manual 418.3 verifies self-employment against Form 1040 adjusted
        # gross income, so a loss can offset other members' income. Pension-health
        # withholding cannot be inferred from generic ordinary or payroll premiums.
        return where(student_exempt, 0, income)
