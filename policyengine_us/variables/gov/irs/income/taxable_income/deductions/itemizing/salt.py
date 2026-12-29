from policyengine_us.model_api import *


def filer_real_estate_taxes(tax_unit, period):
    # Schedule A line 5b belongs to the filers. A minor filing alone
    # can lack an inferred adult head but still pays their own tax.
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", period) | tax_unit.project(
        tax_unit.nb_persons() == 1
    )
    return tax_unit.sum(where(filer, person("real_estate_taxes", period), 0))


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
