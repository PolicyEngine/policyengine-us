from policyengine_us.model_api import *


def income_amount(population, name, period):
    """Keep reported cents that would otherwise be lost in float32 storage."""
    amount = population(name, period).astype(np.float64)
    simulation = population.simulation
    # US simulations move wages to pre-response inputs. Use the original
    # situation (also retained by the US SimulationBuilder hook) only when
    # the entity, period and stored amount still match.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    if not situation or situation.get("axes"):
        return amount

    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    if default:
        default = to_period(default)
        if period.unit == YEAR:
            default = default.this_year
    records = situation.get(population.entity.plural, {})
    for i, entity_id in enumerate(population.ids):
        reported = records.get(entity_id, {}).get(name)
        if isinstance(reported, dict):
            key = period.start.year if period.unit == YEAR else str(period)
            reported = reported.get(str(period), reported.get(key))
        elif period != default:
            continue
        if isinstance(reported, (int, float)) and np.float32(reported) == amount[i]:
            amount[i] = reported
    return amount


def annual_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.md.msde.ccs.income
    person = spm_unit.members
    year = period.this_year
    # COMAR .02B(28)(c)(v) treats a dealer's net proceeds as self-employment.
    # Apply (c)(xiii) to each earner before summing the family's business income.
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
        income += income_amount(person, source, year)
    return spm_unit.sum(income)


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
