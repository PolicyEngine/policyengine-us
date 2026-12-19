from policyengine_us.model_api import *


def reported_amount(population, name, period):
    """Recover reported cents and distinguish omitted rows from explicit zeros."""
    amount = population(name, period).astype(np.float64)
    simulation = population.simulation
    # Core fills missing rows of an input array with zeros. Only the original
    # situation distinguishes those rows, including for SimulationBuilder.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    records = (situation or {}).get(population.entity.plural)
    if not records or situation.get("axes"):
        # Without individual records, use the supplied array as stored.
        return amount, np.ones_like(amount, dtype=bool)

    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    if default:
        default = to_period(default)
        if period.unit == YEAR:
            default = default.this_year
    supplied = np.zeros_like(amount, dtype=bool)
    for i, entity_id in enumerate(population.ids):
        reported = records.get(entity_id, {}).get(name)
        if isinstance(reported, dict):
            key = period.start.year if period.unit == YEAR else str(period)
            reported = reported.get(str(period), reported.get(key))
        elif period != default:
            continue
        if isinstance(reported, (int, float)):
            supplied[i] = True
            # Never undo changes made to the stored value after submission.
            if np.float32(reported) == amount[i]:
                amount[i] = reported
    return amount, supplied


def income_amount(person, name, year):
    """Sum additive income components before Core rounds their total to float32."""
    amount, supplied = reported_amount(person, name, year)
    variable = person.entity.get_variable(name)
    parts = variable.adds
    if (
        isinstance(parts, list)
        and parts
        and not variable.subtracts
        and not variable.is_neutralized
        and not supplied.all()
    ):
        # This includes pre-response wages and any modeled wage adjustments.
        total = sum(income_amount(person, part, year) for part in parts)
        return where(supplied, amount, total)
    return amount


def annual_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.md.msde.ccs.income
    person = spm_unit.members
    year = period.this_year
    # COMAR .02B(28)(c)(v) treats a dealer's net proceeds as self-employment.
    # Apply (c)(xiii) to wages and business income, leaving unearned income intact.
    public_school = person("is_in_k12_school", year) & ~person(
        "is_in_k12_nonpublic_school", year
    )
    exempt = (person("age", year) < p.countable_income.earnings_exclusion_age) | (
        person("is_child", year) & public_school
    )
    business = income_amount(person, "self_employment_income", year) + income_amount(
        person, "md_ccs_business_property_sale_proceeds", year
    )
    income = where(exempt, 0, business * (1 - p.self_employment_deduction_rate))
    for source in p.countable_income.sources:
        amount = income_amount(person, source, year)
        income += where(exempt, 0, amount) if source == "employment_income" else amount
    return spm_unit.sum(income)


def annual_assessment(spm_unit, period, parameters):
    """Use a reported monthly assessment only for the family that supplied it."""
    if has_input_for_period(spm_unit.simulation, "md_ccs_countable_income", period):
        monthly, supplied = reported_amount(spm_unit, "md_ccs_countable_income", period)
        annual = monthly * MONTHS_IN_YEAR
        if supplied.all():
            return annual
        return where(
            supplied, annual, annual_countable_income(spm_unit, period, parameters)
        )
    return annual_countable_income(spm_unit, period, parameters)


class md_ccs_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Maryland Child Care Scholarship (CCS) countable income"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.02",
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.03",
    )

    def formula(spm_unit, period, parameters):
        return annual_countable_income(spm_unit, period, parameters) / MONTHS_IN_YEAR
