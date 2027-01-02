from functools import reduce

from policyengine_us.model_api import *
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
        "benefit years whose income year precedes it. Any input the household "
        "holds for the year two years prior, or earlier, turns this off: the "
        "year's inputs are then taken as given. Another household's input in "
        "the same simulation doesn't. An array set after the simulation was "
        "built is an input of every household, and a dataset counts as one "
        "household. "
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
        # Each return follows its own household's inputs, not a neighbor's.
        # Without any, the benefit year stands in.
        first_input_year = tax_unit.min(earliest_input_year_by_household(simulation))
        first_input_year = where(
            np.isfinite(first_input_year), first_input_year, period.start.year
        )
        # Where inputs start after the year two years prior, use the earliest
        # year that has them, which may be the benefit year itself.
        source_year = where(
            first_input_year <= prior_period.start.year,
            prior_period.start.year,
            max_(first_input_year, FIRST_MODELED_YEAR),
        )
        result = tax_unit.empty_array()
        for year in np.unique(source_year[source_year >= FIRST_MODELED_YEAR]):
            source_period = period.offset(int(year) - period.start.year, "year")
            magi = tax_unit("medicare_irmaa_tax_year_magi", source_period)
            if source_period != prior_period:
                index = reduce(getattr, LOOKBACK_DEFLATOR.split("."), parameters)
                magi = (
                    magi
                    * index_at(index, prior_period.start)
                    / index_at(index, source_period.start)
                )
            result = where(source_year == year, magi, result)
        if np.all(source_year >= FIRST_MODELED_YEAR):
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
        return where(source_year < FIRST_MODELED_YEAR, magi, result)
