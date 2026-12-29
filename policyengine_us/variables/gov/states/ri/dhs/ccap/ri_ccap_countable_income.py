from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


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


def financial_unit(spm_unit, year, p):
    person = spm_unit.members
    parent = person("is_tax_unit_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    child = dependent & (person("age", year) <= p.child_age_limit)
    # Keep all members and earnings together when roles are incomplete.
    resolved = spm_unit.any(parent) & ~spm_unit.any(parent == dependent)
    use_roles = resolved & (p.child_age_limit > 0)
    size = where(
        use_roles, spm_unit.sum(parent | child), spm_unit("spm_unit_size", year)
    )
    apply_roles = spm_unit.project(use_roles)
    return ~apply_roles | parent | child, apply_roles & child, size


def annual_income_cents(spm_unit, period, parameters):
    p = parameters(period).gov.states.ri.dhs.ccap.income.countable_income
    person = spm_unit.members
    year = period.this_year
    member, child, size = financial_unit(spm_unit, year, p)
    total = np.zeros(person.count, dtype=np.float64)
    for source in p.sources:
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
    return (p.income.fpl_rate.child_care_worker > 0) & spm_unit.any(
        person("is_tax_unit_head_or_spouse", year)
        & person("ri_ccap_works_in_child_care", period)
        & (person("weekly_hours_worked", year) >= p.activity_requirements.weekly_hours)
    )


class ri_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.RI
    reference = "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.2"

    def formula(spm_unit, period, parameters):
        income, _ = annual_income_cents(spm_unit, period, parameters)
        return income / (100 * MONTHS_IN_YEAR)
