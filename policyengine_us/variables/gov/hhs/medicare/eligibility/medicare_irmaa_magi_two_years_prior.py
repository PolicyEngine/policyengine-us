from functools import reduce

from policyengine_us.model_api import *
from policyengine_us.tools.general import _record_years, _visible_inputs
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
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


class medicare_irmaa_magi_two_years_prior(Variable):
    value_type = float
    dtype = np.float64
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
        "known zero MAGI. "
        "When the household holds no input for the year two years prior or "
        "any earlier year, every input would read as its default there, so "
        "PolicyEngine instead uses the IRMAA MAGI of the earliest year it "
        "holds inputs for (no earlier than 2015, the first year it models), "
        "deflated to the year two years prior by "
        "calibration.gov.cbo.income_by_source.adjusted_gross_income_per_capita, "
        "the index that extends single-year datasets to later years. A "
        "single-year dataset thus supplies its own year's income to the two "
        "benefit years whose income year precedes it. Any input supplied for "
        "the year two years prior, or earlier, turns this off: the year's "
        "inputs are then taken as given. "
        "When the earliest input year is the benefit year itself, as for a "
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
        simulation = tax_unit.simulation
        homes = simulation.populations["household"]
        first = tax_unit.min(
            homes.project(earliest_input_year_by_household(simulation))
        )
        first = where(np.isfinite(first), first, period.start.year)
        lag = prior_period.start.year
        years = where(first <= lag, lag, np.maximum(first, FIRST_MODELED_YEAR))
        result = tax_unit.empty_array()
        for year in np.unique(years):
            if year < FIRST_MODELED_YEAR:
                continue
            source = period.offset(int(year) - period.start.year, "year")
            magi = tax_unit("medicare_irmaa_tax_year_magi", source)
            if source != prior_period:
                index = reduce(getattr, LOOKBACK_DEFLATOR.split("."), parameters)
                magi = (
                    magi.astype(np.float64)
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
            # A supplied total, even zero, overrides the parts only on its
            # own return. A later array or dataset supplies every return.
            situation = getattr(simulation, "situation_input", None) or getattr(
                simulation, "_ltss_builder_input", None
            )
            records = (situation or {}).get("tax_units") or {}
            writes = getattr(simulation.get_holder(total), "_ltss_set_inputs", ())
            if not records or any(
                name == total and when == prior_period and (branch, when) in writes
                for name, branch, when in _visible_inputs(simulation)
            ):
                magi = supplied
            else:
                owns = [
                    lag
                    in _record_years(record.get(total), simulation.default_input_period)
                    for record in records.values()
                ]
                magi = where(np.resize(owns, tax_unit.count), supplied, magi)
        return where(years < FIRST_MODELED_YEAR, magi, result)
