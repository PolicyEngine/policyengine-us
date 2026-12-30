from policyengine_us.model_api import *
from policyengine_us.tools.tax_unit_roles import dependents_on_return


def payments_count_on_return(tax_unit, period):
    # Count only nondependents' payments unless the return may be missing
    # a filer: no identified filer, a missing joint filer, or a spouse
    # treated as a dependent in a two-person marriage on this return.
    person = tax_unit.members
    dependent, pair = dependents_on_return(person, period)
    filers = tax_unit.sum(~dependent)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    missing_spouse = dependent & pair & person.marital_unit.any(~dependent)
    unresolved = (filers == 0) | (joint & (filers <= 1)) | tax_unit.any(missing_spouse)
    return ~dependent | tax_unit.project(unresolved)


def filer_real_estate_taxes(tax_unit, period):
    eligible = payments_count_on_return(tax_unit, period)
    return tax_unit.sum(
        where(eligible, tax_unit.members("real_estate_taxes", period), 0)
    )


class salt(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "State and local taxes subject to the SALT deduction"
    unit = USD
    reference = "https://www.ecfr.gov/current/title-26/section-1.164-1"

    def formula(tax_unit, period, parameters):
        sources = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.sources
        total = tax_unit.empty_array()
        for source in sources:
            if source == "real_estate_taxes":
                total += filer_real_estate_taxes(tax_unit, period)
            else:
                total += add(tax_unit, period, [source])
        return total
