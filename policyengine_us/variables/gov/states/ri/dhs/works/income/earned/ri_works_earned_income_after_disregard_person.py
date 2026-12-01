from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    meets_dependent_child_age_test,
)


class ri_works_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island Works earned income after disregard per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        # PDF pages 11-12, 102, 108, 123
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=11",
        # PDF pages 11-12, 103, 109, 124
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13521_20261021084330680.pdf#page=11",
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        # Per 218-RICR-20-00-2.15: Disregard $525 + 50% of remainder
        # "This disregard is allowed for each individual who has
        # otherwise been found eligible to receive cash assistance."
        p = parameters(period).gov.states.ri.dhs.works.income.earned_income_disregard
        gross_earned = person("tanf_gross_earned_income", period)
        after_flat_disregard = max_(gross_earned - p.amount, 0)
        return after_flat_disregard * (1 - p.rate)

    def formula_2025_02_16(person, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works.income
        year = period.this_year
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        parent = person("is_parent", year) | person("is_pregnant", year)
        # A minor parent can head a unit with no inferred tax head or spouse.
        minor_head = parent & ~person.spm_unit.any(head_or_spouse)
        dependent_child = meets_dependent_child_age_test(
            person, period, p.dependent_child_age_limit
        ) & ~(head_or_spouse | minor_head)
        after_disregard = ri_works_earned_income_after_disregard_person.formula(
            person, period, parameters
        )
        return where(dependent_child, 0, after_disregard)
