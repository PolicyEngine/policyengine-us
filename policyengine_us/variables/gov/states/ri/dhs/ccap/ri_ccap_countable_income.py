from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
)

# Assumption shared with Hawaii's hi_ccap_is_dependent_parent, not an RI rule.
FILER_PARENT_AGE_GAP = 15


def entered(population, name, period, annual_only=False):
    """Identify the rows that supplied this period's input, including zero."""
    simulation = population.simulation
    if not has_input_for_period(simulation, name, period):
        return np.zeros(population.count, dtype=bool)
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(population.entity.plural, {})
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )
    mask = []
    for row in rows.values():
        value = row.get(name)
        dated = value if isinstance(value, dict) else {default: value}
        periods = [
            to_period(key) if key is not None else period
            for key, amount in dated.items()
            if amount is not None
        ]
        if annual_only:
            # A separate month changes the shares of the remaining annual balance.
            mask.append(
                period.this_year in periods
                and not any(
                    key != period.this_year and period.this_year.contains(key)
                    for key in periods
                )
            )
        else:
            mask.append(any(key.contains(period) for key in periods))
    if annual_only and not any(mask):
        return np.zeros(population.count, dtype=bool)
    if any(mask) and population.count % len(mask) == 0:
        return np.tile(mask, population.count // len(mask))
    # Programmatic array inputs cover the entire population.
    return np.ones(population.count, dtype=bool)


def cents(amount):
    """Recover a cent only if it round-trips to the stored source amount."""
    scaled = amount.astype(np.float64) * 100
    nearest = np.rint(scaled)
    return where((nearest / 100).astype(amount.dtype) == amount, nearest, scaled)


def monthly_source_cents(population, name, period):
    monthly = population(name, period)
    annual = entered(population, name, period, annual_only=True)
    # Recover a split annual input only when the cent divides back to this share.
    scaled = monthly.astype(np.float64) * MONTHS_IN_YEAR * 100
    nearest = np.rint(scaled)
    split = (nearest / (100 * MONTHS_IN_YEAR)).astype(monthly.dtype)
    return where(annual & (split == monthly), nearest, cents(monthly) * MONTHS_IN_YEAR)


def family_roles(spm_unit, year, p):
    """Return parents, dependent children and units with resolved membership."""
    person = spm_unit.members
    filer = person("is_tax_unit_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    age = person("age", year)
    limit = p.income.countable_income.child_age_limit
    child = dependent & (age <= limit)
    adult = dependent & ~child
    resolved = spm_unit.any(filer) & ~spm_unit.any(filer == dependent) & (limit > 0)
    if limit == 0 or (not adult.any() and not (spm_unit.sum(filer) > 1).any()):
        return filer, child, resolved

    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    both_known = (first != 0) & (second != 0) & (first != second)
    parent1, parent2 = co_resident_parent_indices(person, year)
    rows = np.arange(person.count)
    has_filer_parent = np.zeros(person.count, dtype=bool)
    named = np.zeros(person.count, dtype=bool)
    possible = np.zeros(person.count, dtype=bool)
    older_relative = person("is_parent_of_filer_or_spouse", year) | person(
        "is_grandparent_of_filer_or_spouse", year
    )
    presumed_relative = ~person("is_full_time_student", year) & (
        person("weekly_hours_worked", year) < p.activity_requirements.weekly_hours
    )
    for index in group_member_indices(person.spm_unit):
        present = index >= 0
        names_me = (parent1[index] == rows) | (parent2[index] == rows)
        named |= present & child[index] & names_me
        other_filer = present & filer[index]
        has_filer_parent |= (
            other_filer & (index != rows) & ((parent1 == index) | (parent2 == index))
        )
        older_relative |= other_filer & names_me
        presumed_relative &= ~other_filer | (age >= age[index] + FILER_PARENT_AGE_GAP)
        sibling = (
            (first != 0) & ((first == first[index]) | (first == second[index]))
        ) | ((second != 0) & ((second == first[index]) | (second == second[index])))
        possible |= (
            present
            & child[index]
            & ~both_known[index]
            & ~sibling
            & (age >= age[index] + PARENT_AGE_GAP)
        )

    # A direct link takes precedence over age and relationship assumptions.
    unknown = adult & ~named & possible & ~older_relative & ~presumed_relative
    sole_filer = filer & (person.tax_unit.sum(filer) == 1)
    filing_child = sole_filer & has_filer_parent & ~named & ~possible
    filer = filer & ~filing_child
    child = child | (filing_child & (age <= limit))

    # § 4.2(A)(26): the financial unit is the children and their parents. A
    # filer whom a child's adult parent names as their own parent is a
    # grandparent. Every child here must name a parent of this unit.
    units = spm_unit.members_entity_id
    named_adult = named & ~child
    elder = np.zeros(person.count, dtype=bool)
    parent_here = np.zeros(person.count, dtype=bool)
    for index in (parent1, parent2):
        here = (index >= 0) & (units[index] == units)
        elder[index[named_adult & here]] = True
        parent_here |= here
    grandparent = filer & ~named & person.tax_unit.any(elder & filer & ~named)
    open_child = spm_unit.any(child & ~parent_here)
    filer = filer & ~(grandparent & ~spm_unit.project(open_child))
    return filer | (adult & named), child, resolved & ~spm_unit.any(unknown)


def financial_unit(spm_unit, year, p):
    parent, child, use_roles = family_roles(spm_unit, year, p)
    # Keep all members and earnings together when roles are incomplete.
    size = where(
        use_roles, spm_unit.sum(parent | child), spm_unit("spm_unit_size", year)
    )
    apply_roles = spm_unit.project(use_roles)
    return ~apply_roles | parent | child, apply_roles & child, size


def annual_income_cents(spm_unit, period, parameters):
    p = parameters(period).gov.states.ri.dhs.ccap
    person = spm_unit.members
    year = period.this_year
    member, child, size = financial_unit(spm_unit, year, p)
    total = np.zeros(person.count, dtype=np.float64)
    for source in p.income.countable_income.sources:
        if source == "ssi":
            # SSI varies by month. A yearly input is divided across the months.
            amount = monthly_source_cents(person, source, period)
        else:
            amount = cents(person(source, year))
        if source in (
            "employment_income",
            "self_employment_income",
            "sstb_self_employment_income",
        ):
            amount = where(child, 0, amount)
        total += amount
    return spm_unit.sum(where(member, total, 0)), size


def family_amounts(spm_unit, period, parameters):
    """Annual income and poverty guideline in cents for the same family."""
    year = period.this_year
    income, size = annual_income_cents(spm_unit, period, parameters)
    state = spm_unit.household("state_group_str", year)
    guideline = fpg(size, state, year, parameters)
    supplied = entered(spm_unit, "spm_unit_fpg", year)
    guideline_cents = where(
        supplied, cents(spm_unit("spm_unit_fpg", year)), np.rint(guideline * 100)
    )
    override = entered(spm_unit, "ri_ccap_countable_income", period)
    if override.any():
        supplied_income = monthly_source_cents(
            spm_unit, "ri_ccap_countable_income", period
        )
        income = where(override, supplied_income, income)
    return income, guideline_cents


def qualifying_worker(spm_unit, period, p):
    person = spm_unit.members
    year = period.this_year
    parent, _, _ = family_roles(spm_unit, year, p)
    return (p.income.fpl_rate.child_care_worker > 0) & spm_unit.any(
        parent
        & person("ri_ccap_works_in_child_care", period)
        & (person("weekly_hours_worked", year) >= p.activity_requirements.weekly_hours)
    )


class ri_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island CCAP countable income"
    documentation = (
        "Name a parent claimed as a dependent in the child's parent_1_id or "
        "parent_2_id. A grown child filing a separate return also needs a "
        "parent entry naming the applicant. Give everyone in the home a "
        "nonzero person_id and use "
        "a different number for a parent who lives elsewhere. If the entries "
        "leave open whether an adult dependent is a parent, the whole SPM "
        "unit counts. A grandparent is excluded when the child's parent "
        "entry names the adult parent and that parent's own entry names "
        "the grandparent, provided each child has a parent in the unit "
        "and no child names the grandparent as a parent."
    )
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.RI
    reference = "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.2"

    def formula(spm_unit, period, parameters):
        income, _ = annual_income_cents(spm_unit, period, parameters)
        return income / (100 * MONTHS_IN_YEAR)
