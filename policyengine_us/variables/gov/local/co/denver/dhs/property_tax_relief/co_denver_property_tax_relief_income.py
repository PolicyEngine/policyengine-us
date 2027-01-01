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


def _dependent_by_age(person, period, parameters):
    """Apply the tax-unit age test when the return has no known head."""
    p = parameters(period).gov.irs.dependent.ineligible_age
    age = person("age", period)
    limit = where(person("is_full_time_student", period), p.student, p.non_student)
    adult = ~person("is_child", period)
    oldest_adult = person.tax_unit.max(where(adult, age, 0))
    couple = person.marital_unit.nb_persons() == 2
    return (age < limit) & (age < oldest_adult) & ~couple


def filers_dependent(person, period, parameters):
    """A dependent of a filer, by this home's own entries."""
    name = "is_tax_unit_dependent"
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    by_age = _dependent_by_age(person, period, parameters)
    # The head's marital partner is a spouse even if under 18.
    partner = (person.marital_unit.nb_persons() == 2) & person.marital_unit.any(head)
    # Without a named spouse, count a possible spouse's income unless
    # age or disability rules them out under the tax-unit spouse test.
    dependent_candidate = (
        person.tax_unit.any(spouse)
        | by_age
        | person("is_permanently_and_totally_disabled", period)
    )
    # Another home's role inputs can leave this return without a head.
    # In that case even the oldest adult can be inferred as a spouse.
    inferred = where(
        person.tax_unit.any(head),
        ~head & ~spouse & ~partner & dependent_candidate,
        by_age,
    )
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
            dependent = filers_dependent(person, period, parameters) | person(
                "claimed_as_dependent_on_another_return", period
            )
            counts = ~dependent | pays
        income = 0
        for source in sources:
            if source not in COLORADO_PAYMENTS:
                income = income + spm_unit.sum(person(source, period) * counts)
        for benefit in COLORADO_PAYMENTS:
            if benefit in sources:
                paid = colorado_payment(person, period, parameters, benefit)
                income = income + spm_unit.sum(paid * counts)
        return income
