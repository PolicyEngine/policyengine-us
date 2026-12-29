from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    linked_child_count,
)


# D.C. Code §§ 4-205.11(b), 4-205.22(b)(2), deemed parent's earnings.
DEEMED_PARENT_WORK_EXPENSE = 90


def annual_cents(person, period, name):
    """Preserve the cents of an input before converting its period."""
    annual = np.rint(person(name, period.this_year).astype(np.float64) * 100)
    if has_input_for_period(person.simulation, name, period):
        monthly = np.rint(person(name, period).astype(np.float64) * 100)
        annual = where(monthly != 0, monthly * 12, annual)
    return annual


def monthly_sources(person, period, names):
    """Sum the listed sources in double precision, before any disregard."""
    amounts = [annual_cents(person, period, name) for name in names]
    return np.sum(amounts, axis=0, dtype=np.float64) / 1200


def monthly_earnings(person, period, parameters):
    """Apply the deductions before aggregating or rounding any member."""
    p = parameters(period).gov.states.dc.dhs.tanf.income
    wages = monthly_sources(person, period, p.sources.earned)
    net = max_(wages - p.deductions.work_related_expense.amount, 0)
    enrolled = person.spm_unit("is_tanf_enrolled", period)
    disregard = p.deductions.earned_income_disregard.percentage
    return where(enrolled, net - net * disregard, net)


def dc_tanf_person_income(person, period, parameters):
    """Income for a proposed unit, without reading actual membership."""
    p = parameters(period).gov.states.dc.dhs.tanf.income
    unearned = monthly_sources(person, period, p.sources.unearned)
    support = annual_cents(person, period, "child_support_received") / 1200
    return monthly_earnings(person, period, parameters), unearned, support


def deemed_parent_wages(person, period, parameters):
    """Deem each excluded SSI parent's net income under § 4-205.11(b)."""
    # Membership uses the pre-membership income calculation above.
    from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
        dc_tanf_parent_evidence,
        dc_tanf_parent_entries,
        dc_tanf_receives_ssi,
    )

    if period.start.year < FIRST_MODELED_YEAR:
        return np.zeros(person.count)
    home = person.spm_unit
    member = person("dc_tanf_is_assistance_unit_member", period)
    adult = person("is_tax_unit_head_or_spouse", period)
    child = person("dc_pap_eligible_child", period) & ~person(
        "dc_gac_eligible_child", period
    )
    year = period.this_year
    _, parent, others_named, _ = dc_tanf_parent_entries(person, period, child)
    # Another family's explicit is_parent can suppress the inferred value.
    # Keep this home's counts and links, including links to grown children.
    may_be_parent = adult & (
        person.tax_unit.any(child)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
        | person("is_parent", year)
    )
    hours = person("weekly_hours_worked", year)
    works = hours > 0
    applicant = ~home("is_tanf_enrolled", period)
    outside = ~member & dc_tanf_receives_ssi(person, period)
    # The applicant can rely on the SSI parent's hours even if the
    # other parent works too few hours to qualify independently.
    required = parameters(period).gov.states.dc.dhs.tanf.work_requirement.required_hours
    youngest = home.min(person("age_in_month", period))
    other_hours = home.sum(member * adult * hours)
    relies_on_hours = applicant & (
        other_hours < required.single_parent.amount.calc(youngest)
    )
    # Removing a separate filer must not replace that person's income
    # with a full grant when the SSI parent has wages to deem.
    separate_filer = home.any(
        adult
        & ~member
        & ~may_be_parent
        & person.tax_unit.any(person("dc_gac_eligible_child", period))
    )
    must_work = home.any(
        member & adult & ~person("dc_tanf_work_requirement_exempt", period)
    )
    # D.C. Code § 4-205.11(b) controls over the ESA Policy Manual (p. 101),
    # which directs staff never to deem SSI recipients' income. Retain
    # the applicant and separate-filer tests only for uncertain parentage.
    identified, nonparent = dc_tanf_parent_evidence(person, period)
    count_wages = (
        adult
        & ~others_named
        & (parent | (may_be_parent & (must_work | separate_filer)))
    )
    sources = parameters(period).gov.states.dc.dhs.tanf.income.sources
    wages = monthly_sources(person, period, sources.earned)
    # § 4-205.22(b)(2)(B) covers the parent and dependents on their
    # return who live here and whose needs the grant does not cover.
    dependent = person("is_tax_unit_dependent", year) & ~member
    units = home.reference_entity.members_entity_id
    size = np.ones(person.count, dtype=int)
    for index in group_member_indices(person.tax_unit):
        size += (index >= 0) & (units[index] == units) & dependent[index]
    payment = parameters(period).gov.states.dc.dhs.tanf.standard_payment
    allowance = payment.amount[min_(size, payment.max_unit_size)]
    # Apply the allowance once against net wages plus the parent's own
    # income. Support belongs to the children and is handled separately.
    other = monthly_sources(
        person,
        period,
        [name for name in sources.unearned if name != "child_support_received"],
    )
    net_wages = max_(wages - DEEMED_PARENT_WORK_EXPENSE, 0)
    deemed = max_(net_wages + other - allowance, 0)
    fallback = (relies_on_hours | separate_filer) & works & count_wages & ~nonparent
    return where(outside & (identified | fallback), deemed, 0)


class dc_tanf_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        excluded = person("dc_tanf_excluded_student_age_dependent", period)
        earned = spm_unit.sum(
            monthly_earnings(person, period, parameters) * (member & ~excluded)
        )
        if has_input_for_period(
            spm_unit.simulation, "dc_tanf_countable_earned_income", period
        ):
            entered = spm_unit("dc_tanf_countable_earned_income", period)
            earned = where(entered != 0, entered, earned)
        income_sources = earned + spm_unit("dc_tanf_countable_unearned_income", period)
        # The earned income is the TANF unit's own. The unearned income still
        # holds that of unrelated children, who get General Assistance for
        # Children, so take theirs off.
        gac_unearned_income = add(
            spm_unit, period, ["dc_gac_countable_unearned_income_person"]
        )
        childcare_deduction = spm_unit("dc_tanf_childcare_deduction", period)
        deemed = spm_unit.sum(deemed_parent_wages(spm_unit.members, period, parameters))
        return max_(
            income_sources + deemed - gac_unearned_income - childcare_deduction, 0
        )
