"""Annual cents for Nebraska budget comparisons, before monthly display."""

from policyengine_us.model_api import *


def cents(value):
    return np.rint(value.astype(float) * 100)


def source_cents(person, year, sources):
    # Preserve supplied aggregates. Otherwise round the underlying sources
    # separately before a float32 aggregate can lose their cents.
    components = {
        "social_security": [
            "social_security_" + name
            for name in ("dependents", "disability", "retirement", "survivors")
        ],
        "pension_income": ["tax_exempt_pension_income", "taxable_pension_income"],
        "total_self_employment_income": [
            "self_employment_income",
            "sstb_self_employment_income",
        ],
    }
    total = np.zeros(person.count)
    for name in sources:
        if name in components and not has_input_for_period(
            person.simulation, name, year
        ):
            for part in components[name]:
                total += cents(person(part, year))
        else:
            total += cents(person(name, year))
    return total


def annual_unearned(person, period, parameters):
    sources = parameters(period.this_year).gov.ssa.ssi.income.sources.unearned
    year = period.this_year
    if has_input_for_period(person.simulation, "ssi_unearned_income", year):
        sources = ["ssi_unearned_income"]
    annual = source_cents(person, year, sources)
    reported = person("ne_aabd_monthly_unearned_income", period)
    return where(reported >= 0, cents(reported) * MONTHS_IN_YEAR, annual) / 100


def liquid_cents(person, year, parameters):
    sources = parameters(year).gov.ssa.ssi.eligibility.resources.countable
    if has_input_for_period(person.simulation, "ssi_countable_resources", year):
        sources = ["ssi_countable_resources"]
    return source_cents(person, year, sources)


def resources(person, period, parameters):
    year = period.this_year
    assets = liquid_cents(person, year, parameters)
    # Allocate joint mortgage debt in proportion to reported ownership.
    value = cents(person("second_residence_value", year))
    if np.any(value > 0):
        debt = cents(person.tax_unit("second_home_mortgage_balance", year))
        total = person.tax_unit.sum(value)[
            person.tax_unit.reference_entity.members_entity_id
        ]
        assets += max_(0, value - np.rint(debt * value / max_(1, total)))
    assets += cents(person("ssi_resources_deemed_from_ineligible_parent", period))
    verified = person("ne_aabd_monthly_resources", period)
    return where(verified >= 0, cents(verified), assets) / 100
