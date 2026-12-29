from functools import reduce

from policyengine_core.errors import VariableNotFoundError
from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.tools.social_security_inputs import (
    SOCIAL_SECURITY_COMPONENTS,
    holds_dataset_inputs,
)
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_last_fall_known import (
    SOURCE_PARTS,
)
from policyengine_us.variables.gov.hhs.medicare.eligibility.medicare_irmaa_tax_year_magi import (
    PERSON_ADDITIONS,
    TAX_UNIT_ADDITIONS,
)

# Per-capita total AGI (IRS SOI for 2015-2018, CBO from 2019): the series that
# extends a single-year dataset's dollar inputs to later years when they have
# no series of their own (DEFAULT_MICRODATA_UPRATING, divided by population).
# Deflating by it runs that projection backward.
LOOKBACK_DEFLATOR = (
    "calibration.gov.cbo.income_by_source.adjusted_gross_income_per_capita"
)


def index_at(index, instant):
    """The index at ``instant``, held at its first value before the series
    begins, as policyengine-core holds an uprating index.

    A reform can leave the series undefined after it begins (a national total
    set to None). There is no index to deflate by then, so refuse rather than
    fall back to the first value.
    """
    value = index(instant)
    if value is not None:
        return value
    # ``values_list`` runs from the latest instant to the earliest.
    first = index.values_list[-1]
    if str(instant) < first.instant_str:
        return first.value
    raise ValueError(f"{index.name} is undefined at {instant}.")


# The gross income list names aggregates. Include their underlying inputs,
# especially the pre-response amounts where simulations store earnings.
RETURN_TOTALS = {"adjusted_gross_income", "medicare_irmaa_tax_year_magi"}
INCOME_COMPONENTS = {
    "irs_gross_income",
    "employment_income",
    "total_self_employment_income",
    "capital_losses",
    "net_business_loss",
    "loss_ald",
    "other_net_gain",
    "short_term_capital_gains",
    "long_term_capital_gains",
    "long_term_capital_gains_before_response",
    "ordinary_dividend_income",
    "total_unemployment_compensation",
    "modeled_state_unemployment_compensation",
    "social_security",
    "disability_benefits",
    "strike_benefits",
    "alimony_income",
    "ak_energy_relief",
    "taxable_dependent_care_benefits_reported",
    "foreign_earned_income_exclusion",
    "above_the_line_deductions",
}
# Calculator records, output overrides and COLA controls are not income.
SOCIAL_SECURITY_INCOME = set(SOCIAL_SECURITY_COMPONENTS) | {
    f"{component}_reported" for component in SOCIAL_SECURITY_COMPONENTS
}


def entered_totals(tax_unit, name, when):
    """Identify explicit zero totals separately from another return's padding."""
    sim = tax_unit.simulation
    situation = (
        getattr(sim, "situation_input", None)
        or getattr(sim, "_ltss_builder_input", None)
        or {}
    )
    records = situation.get("tax_units", {})

    def entered(record):
        entries = record.get(name)
        if not isinstance(entries, dict):
            entries = {sim.default_input_period: entries}
        return any(
            value is not None and to_period(key) == when
            for key, value in entries.items()
        )

    # A single-return set_input has no padding. In a multi-return array
    # without individual records only a nonzero amount identifies its owner.
    if tax_unit.count == 1:
        return True
    return np.array([entered(records.get(key, {})) for key in tax_unit.ids])


def income_years(tax_unit, period, parameters):
    """First year of income on each return, capped below at the lookback."""
    sim = tax_unit.simulation
    lag = period.start.year - 2
    # A complete dataset includes even the returns with no income. Earlier
    # return inputs can still precede the dataset (e.g. in a branch).
    # Core sets the default calculation period from the dataset on load.
    missing = np.iinfo(np.int32).max
    first = (
        to_period(sim.default_calculation_period).start.year
        if holds_dataset_inputs(sim)
        else missing
    )
    years = np.full(tax_unit.count, first)
    if first <= lag:
        return np.full(tax_unit.count, lag)

    irs = parameters(period).gov.irs
    sources = (
        RETURN_TOTALS
        | INCOME_COMPONENTS
        | SOCIAL_SECURITY_INCOME
        | {
            *irs.gross_income.sources,
            *irs.ald.filer_amounts_recorded_on_dependents,
            *PERSON_ADDITIONS,
            *TAX_UNIT_ADDITIONS,
        }
    )
    # Reuse the prior-income component map for these federal aggregates.
    # Only the date comes from the parts. MAGI still uses the full totals,
    # including modeled unemployment insurance.
    sources |= {part for source in sources for part in SOURCE_PARTS.get(source, ())}
    for name in sorted(sources):
        try:
            holder = sim.get_holder(name)
        except VariableNotFoundError:
            # A reform can remove a variable after its input was recorded.
            continue
        person_amount = holder.population.entity.key == "person"
        population = tax_unit.members if person_amount else tax_unit
        for when in holder.get_input_periods(sim.branch_name):
            year = when.start.year
            if year >= first:
                continue
            # Only read periods confirmed as visible inputs. Neutralized
            # sources read at their defaults. A return total can be zero,
            # so check separately that the input is still in force.
            values = population(name, when)
            present = (values != 0) & (values != holder.default_array())
            if name in RETURN_TOTALS and has_input_for_period(sim, name, when):
                present |= entered_totals(tax_unit, name, when)
            if not np.any(present):
                continue
            if person_amount:
                roles = when if year >= FIRST_MODELED_YEAR else period
                ald = parameters(roles).gov.irs.ald
                if name not in ald.filer_amounts_recorded_on_dependents:
                    present &= ~tax_unit.members("is_tax_unit_dependent", roles)
                present = tax_unit.any(present)
            years[present] = np.minimum(years[present], year)
    years[years == missing] = period.start.year
    return where(years <= lag, lag, np.maximum(years, FIRST_MODELED_YEAR))


class medicare_irmaa_magi_two_years_prior(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicare IRMAA MAGI from two years prior"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395r#i_4",
        "https://www.law.cornell.edu/uscode/text/26/135#c_1",
        "https://www.irs.gov/pub/irs-prior/f8815--2025.pdf#page=3",
    )
    documentation = (
        "Modified adjusted gross income from two years before the benefit "
        "year, which sets Medicare IRMAA charges "
        "(medicare_irmaa_tax_year_magi for that year). Callers may provide "
        "this value directly for the benefit year, including zero for a "
        "known zero MAGI. If the return's income history starts later, "
        "estimate from its earliest income year (the benefit year if none, "
        "no earlier than 2015), deflated by "
        "calibration.gov.cbo.income_by_source.adjusted_gross_income_per_capita. "
        "An earlier Illinois support or resident entry could previously "
        "select a blank year and cut annual charges by $1,148.40 or $6,355.20. "
        "With 2024 income missing, the 2026 estimates for single workers "
        "earning $130,000 or $250,000 remain $3,583.20 or $8,790 for gross "
        "Part B plus the Part D adjustment. Known zero gives $2,434.80. "
        "When the earliest income year is the benefit year itself, as for a "
        "household entered for one year or a dataset's own year, the income "
        "two years prior is imputed from the benefit year's income, so the "
        "charges then move with that income in reforms and counterfactual "
        "branches, as they do under "
        "gov.simulation.medicare_irmaa_uses_current_year_income but "
        "deflated. Provide this value, or inputs for the year two years "
        "prior, to hold it fixed. "
        "Total AGI in that index is IRS Statistics of Income actuals for "
        "2015 to 2018 and CBO's series from 2019. The index begins in 2015 "
        "and is held at its 2015 value before then, so a household entered "
        "for 2016 alone gets that year's income times the index for 2015 "
        "over the index for 2016, slightly more than that income because "
        "per-capita AGI fell from 2015 to 2016. "
        "When inputs reach back to 2013 or 2014 and the year two years prior "
        "is one of those years, its income cannot be computed: only income "
        "provided for it counts, and the rest is zero."
    )

    def formula(tax_unit, period, parameters):
        prior_period = period.offset(-2, "year")
        years = income_years(tax_unit, period, parameters)
        result = tax_unit.empty_array()
        for year in np.unique(years):
            if year < FIRST_MODELED_YEAR:
                continue
            source = period.offset(int(year) - period.start.year, "year")
            magi = tax_unit("medicare_irmaa_tax_year_magi", source)
            if source != prior_period:
                index = reduce(getattr, LOOKBACK_DEFLATOR.split("."), parameters)
                magi = (
                    magi
                    * index_at(index, prior_period.start)
                    / index_at(index, source.start)
                )
            result = where(years == year, magi, result)
        if not np.any(years < FIRST_MODELED_YEAR):
            return result
        # Inputs reach back to 2013 or 2014, before the parameters begin, so
        # income for those years cannot be computed. Use income provided for
        # them and treat the rest as zero. Reading stored values computes and
        # caches nothing for those years; tax unit roles are the benefit
        # year's.
        simulation = tax_unit.simulation
        filer_amounts = parameters(
            period
        ).gov.irs.ald.filer_amounts_recorded_on_dependents
        dependent = tax_unit.members("is_tax_unit_dependent", period)

        def provided(variable, population):
            holder = simulation.get_holder(variable)
            branch_name = simulation.branch_name
            # A neutralized variable reads as its default. Otherwise count only
            # an entered value: a stored value may have been calculated, so the
            # result would depend on what was calculated first.
            if (
                holder.variable.is_neutralized
                or prior_period in holder.get_input_periods(branch_name)
            ):
                return holder.get_array(prior_period, branch_name)
            if variable == "section_911_excluded_income":
                # Defaults to the stacking amount, as its formula does.
                return provided("foreign_earned_income_exclusion", population)
            return population.empty_array()

        magi = provided("adjusted_gross_income", tax_unit)
        for variable in TAX_UNIT_ADDITIONS:
            magi = magi + provided(variable, tax_unit)
        for variable in PERSON_ADDITIONS:
            amount = provided(variable, tax_unit.members)
            if variable not in filer_amounts:
                amount = where(dependent, 0, amount)
            magi = magi + tax_unit.sum(amount)
        total = "medicare_irmaa_tax_year_magi"
        if has_input_for_period(simulation, total, prior_period):
            supplied = provided(total, tax_unit)
            owns = (supplied != 0) | entered_totals(tax_unit, total, prior_period)
            magi = where(owns, supplied, magi)
        return where(years < FIRST_MODELED_YEAR, magi, result)
