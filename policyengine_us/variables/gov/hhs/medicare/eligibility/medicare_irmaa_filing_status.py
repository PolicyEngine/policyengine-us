from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


class medicare_irmaa_filing_status(Variable):
    value_type = Enum
    possible_values = FilingStatus
    default_value = FilingStatus.SINGLE
    entity = TaxUnit
    definition_period = YEAR
    label = "Filing status on the tax return used for Medicare IRMAA"
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/418.1120#b",
        "https://www.law.cornell.edu/cfr/text/20/418.2120#b",
        "https://secure.ssa.gov/poms.nsf/lnx/0601101020",
    )
    documentation = (
        "Filing status for Parts B and D, normally from two years earlier. "
        "Supply filing_status for that tax year or supply this value directly "
        "for the premium year. A filing status supplied for that tax year "
        "does not stop medicare_irmaa_magi_two_years_prior from imputing that "
        "year's income. Without a reported historical filing status, "
        "the premium year's status is used as a proxy. With the current-year "
        "income option, the default is the premium year's filing status. "
        "If you change which tax units reported historical returns in a "
        "mixed situation, rebuild the simulation to refresh the missing entries."
    )

    def formula(tax_unit, period, parameters):
        use_current = parameters(
            period
        ).gov.simulation.medicare_irmaa_uses_current_year_income
        prior = period.offset(-2, "year")
        if not use_current and has_input_for_period(
            tax_unit.simulation, "filing_status", prior
        ):
            historical = tax_unit("filing_status", prior)
            missing = tax_unit("medicare_irmaa_missing_return_status", prior)
            status = where(missing, tax_unit("filing_status", period), historical)
        else:
            status = tax_unit("filing_status", period)

        # A direct SSA determination may be supplied for just one tax unit.
        if has_input_for_period(
            tax_unit.simulation, "medicare_irmaa_reported_filing_status", period
        ):
            reported = tax_unit("medicare_irmaa_reported_filing_status", period)
            return where(
                reported == reported.possible_values.UNREPORTED, status, reported
            )
        return status


def annual_irmaa(person, period, scales):
    tax_unit = person.tax_unit
    filing_status = tax_unit("medicare_irmaa_filing_status", period)
    magi = tax_unit("medicare_irmaa_magi", period)
    separate = filing_status == FilingStatus.SEPARATE
    lived_apart = tax_unit("medicare_irmaa_lived_apart_all_tax_year", period)
    monthly = select(
        [
            filing_status == FilingStatus.JOINT,
            separate & ~lived_apart,
            filing_status == FilingStatus.HEAD_OF_HOUSEHOLD,
            filing_status == FilingStatus.SURVIVING_SPOUSE,
        ],
        [
            scales.joint.calc(magi),
            scales.separate.calc(magi),
            scales.head_of_household.calc(magi),
            scales.surviving_spouse.calc(magi),
        ],
        default=scales.single.calc(magi),
    )
    return monthly * MONTHS_IN_YEAR
