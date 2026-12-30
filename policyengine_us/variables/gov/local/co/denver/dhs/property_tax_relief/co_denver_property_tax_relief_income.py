from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._applicant import (
    COLORADO_PAYMENTS,
    colorado_payment,
)
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._constants import (
    FIRST_MODELED_YEAR,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def filers_dependent(person, period):
    """A dependent of a filer, by this home's own entries."""
    name = "is_tax_unit_dependent"
    filer = person("is_tax_unit_head", period) | person("is_tax_unit_spouse", period)
    # Once one home enters a role, Core stores false for people without an
    # entry. Without a filer on the return everybody's income counts.
    inferred = ~filer & person.tax_unit.any(filer)
    return where(reported(person, name, period), person(name, period), inferred)


class co_denver_property_tax_relief_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief income"
    definition_period = YEAR
    reference = (
        "https://web.archive.org/web/20240803030400/https://denvergov.org/files/assets/public/v/2/denver-human-services/documents/property-tax-relief/dptr-instructions-2023.pdf#page=1",
        # PDF pages 3-5
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        sources = p.income_sources
        person = spm_unit.members
        if period.start.year < FIRST_MODELED_YEAR:
            counts = person.filled_array(True)
        else:
            # A dependent's income doesn't count. A dependent who pays the rent or the
            # tax is the applicant, and an applicant's income does.
            pays = (person("rent", period) > 0) | (
                person("real_estate_taxes", period) > 0
            )
            counts = ~filers_dependent(person, period) | pays
        income = 0
        for source in sources:
            if source not in COLORADO_PAYMENTS:
                income = income + spm_unit.sum(person(source, period) * counts)
        for benefit in COLORADO_PAYMENTS:
            if benefit in sources:
                paid = colorado_payment(person, period, parameters, benefit)
                income = income + spm_unit.sum(paid * counts)
        return income
