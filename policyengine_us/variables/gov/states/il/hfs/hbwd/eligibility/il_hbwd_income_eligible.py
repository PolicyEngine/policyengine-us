from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)
from policyengine_us.variables.gov.states.il.hfs.hbwd.income.il_hbwd_countable_income import (
    dependent_child,
)
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    HBWD_TABLE_START,
    MONTH_TO_YEAR_CENTS,
    hbwd_input_cents,
    yearly_countable_income,
)


def adult_budget(person, year, minor, child, earned, other, child_limit):
    """Count the same people for income and family size under 120.510(f)."""
    applicant = np.arange(person.count)
    filer = person("is_tax_unit_head_or_spouse", year)
    tax = person.tax_unit.reference_entity.members_entity_id
    marital = person.marital_unit.reference_entity.members_entity_id
    spouse = np.full(person.count, -1)
    for row in group_member_indices(person.spm_unit):
        joint = filer & filer[row] & (tax == tax[row])
        partner = (row >= 0) & (row != applicant) & ((marital == marital[row]) | joint)
        spouse = where(partner, row, spouse)

    first, second = co_resident_parent_indices(person, year)
    named = np.maximum(first, second)
    blank = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    age = person("age", year)
    own_child = person("own_children_in_household", year) > 0
    # A separate return alone doesn't establish independence under 120.510(f).
    # Keep linked children when claimability is unknown or another parent claims them.
    claimable = "claimable_as_dependent_on_another_return"
    # The default head formula only selects adults. A minor on a
    # return without adults can file independently without a head entry.
    minor_return = ~person.tax_unit.any(~minor) & ~reported(
        person, "is_tax_unit_head", year
    )
    independent = (
        (person("is_tax_unit_head", year) | minor_return)
        & reported(person, claimable, year)
        & ~person(claimable, year)
        & ~person("claimed_as_dependent_on_another_return", year)
    )
    income = earned + other + where(spouse >= 0, earned[spouse] + other[spouse], 0)
    size = 1 + (spouse >= 0)
    for row in group_member_indices(person.spm_unit):
        linked = (first[row] == applicant) | (second[row] == applicant)
        linked |= (spouse >= 0) & ((first[row] == spouse) | (second[row] == spouse))
        # A filer may be the unnamed parent. The 16-year gap is an
        # inference from ages, not a limit on parents under 120.510(f).
        close = np.abs(age - age[named[row]]) < 16
        dependent = (
            child[row]
            & filer
            & (tax[row] == tax)
            & ((named[row] < 0) | (blank[row] & (own_child | close)))
        )
        include = (
            (row >= 0)
            & (row != applicant)
            & (row != spouse)
            & minor[row]
            & ((linked & ~independent[row]) | dependent)
        )
        # Section 120.510(f)(3) allows each child to be left out.
        # Since 2022 the guideline increases equally for each child.
        # Compare the extra income with that increase in annual cents.
        include &= other[row] <= child_limit
        income += where(include, other[row], 0)
        size += include
    return income, size


class il_hbwd_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Health Benefits for Workers with Disabilities income eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.hfs.hbwd.eligibility
        earned, other = yearly_countable_income(
            person,
            period,
            parameters,
            senior=False,
            hbwd_eligibility=period.start >= HBWD_TABLE_START,
        )
        unit = person.spm_unit.reference_entity
        child = dependent_child(person, period)
        income = unit.sum(where(child, 0, earned) + other)
        # A young applicant still counts their own wages under 120.510(f)(1).
        own = where(child, earned, 0)
        name = "il_hbwd_countable_income"
        income = hbwd_input_cents(
            unit, name, period, unit.project(income) + own, project=True
        )
        guideline = person.spm_unit("spm_unit_fpg", period.this_year).astype(float)
        limit = guideline * p.income.limit
        if period.start < HBWD_TABLE_START:
            return income <= limit * 100
        year = period.this_year
        group = person.household("state_group_str", year)
        minor = person("age_in_month", period) < 18
        # A reported unit budget keeps the unit's guideline as well.
        calculate = ~minor & ~unit.project(reported(unit, name, period))
        if calculate.any():
            extra = parameters(year).gov.hhs.fpg.additional_person[group]
            child_limit = extra.astype(np.float64) * p.income.limit * 100
            budget, size = adult_budget(
                person, year, minor, child, earned, other, child_limit
            )
            income = where(calculate, budget, income)
            limit = where(
                calculate & (size != person.spm_unit.nb_persons()),
                fpg(size, group, year, parameters) * p.income.limit,
                limit,
            )
        # Section 120.510(f) lists no parental income for a child applicant.
        # An entered family budget therefore applies only to the adult test.
        if child.any():
            income = where(child, earned + other, income)
            limit = where(
                child, fpg(1, group, year, parameters) * p.income.limit, limit
            )
        # PM 06-24-06 and WAG 15-04-03 examples 1-4 drop cents from each
        # monthly source and expense. An entered budget is one amount.
        # Compare whole dollars to the full 350% limit.
        return np.floor(income / MONTH_TO_YEAR_CENTS) <= limit / 12
