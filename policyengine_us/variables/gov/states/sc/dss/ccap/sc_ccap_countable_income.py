from policyengine_us.model_api import *


def person_annual_cents(person, period, parameters):
    p = parameters(period).gov.states.sc.dss.ccap.income.countable_income
    year = period.this_year
    age = person("age", year)
    student = person("is_in_secondary_school", year)
    child = (age < p.minor_age_limit) | (student & (age < p.student_age_limit))
    parent = person("is_tax_unit_head_or_spouse", year) | person("is_parent", year)
    exclude_earnings = child & ~parent

    wages = business = other = np.zeros_like(age, dtype=np.float64)
    for name in p.sources:
        cents = np.rint(person(name, year).astype(np.float64) * 100)
        if name in p.business_sources:
            business = business + cents
        elif name in p.wage_sources:
            wages = wages + cents
        else:
            other = other + cents
    # Net the person's businesses together before applying the loss floor.
    earnings = where(exclude_earnings, 0, wages + max_(business, 0))
    outside = person("sc_ccap_is_outside_family", year)
    return where(outside, 0, other + earnings)


class sc_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=32",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=33",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income.countable_income
        return add(spm_unit, period, p.sources)

    def formula_2025_01_01(spm_unit, period, parameters):
        cents = person_annual_cents(spm_unit.members, period, parameters)
        return max_(spm_unit.sum(cents), 0) / (100 * MONTHS_IN_YEAR)
