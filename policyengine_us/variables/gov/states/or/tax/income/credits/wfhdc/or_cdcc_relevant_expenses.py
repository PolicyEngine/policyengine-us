from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class or_cdcc_relevant_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon working family household and dependent care expenses"
    unit = USD
    definition_period = YEAR
    reference = "https://oregon.public.law/statutes/ors_315.264"
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        p_cdcc = parameters(period).gov.irs.credits.cdcc
        p_or = parameters(period).gov.states["or"].tax.income.credits.wfhdc

        # ORS 315.264(1)(a) covers expenses of a type allowable under IRC
        # §21: childcare plus care for a disabled adult qualifying
        # individual (care_expenses). The federal rule leaves out childcare
        # for a child who is not a qualifying individual because a filer can
        # be claimed as a dependent.
        childcare = tax_unit("cdcc_qualifying_childcare_expenses", period)
        adult_care = add(tax_unit, period, ["care_expenses"])
        expenses = childcare + adult_care
        # Keep an aggregate count when there are no individual child details.
        capped_eligible_people = tax_unit("capped_count_cdcc_eligible", period)
        if period.start.year >= 2016:
            person = tax_unit.members
            age = person("age", period)
            excluded = ~person("is_related_to_head_or_spouse", period)
            if period.start.year >= 2019:
                excluded = excluded | ~person(
                    "eitc_child_lived_with_taxpayer_more_than_half_year", period
                )
            excluded_child = (
                person("is_tax_unit_dependent", period)
                & (age <= p_or.child_age_limit)
                & excluded
            )
            # IRC 21(b)(1): an unrelated child can still qualify by disability.
            qualifying = person("or_wfhdc_qualifying_individual", period)
            # The federal annual age count misses pre-birthday care.
            turned_thirteen = (
                qualifying
                & (age == p_or.child_age_limit + 1)
                & (
                    each_age_in_month(person, period.first_month)
                    <= p_or.child_age_limit
                )
            )
            # IRC 21(b)(1)(C) allows at most one spouse.
            filer = person("is_tax_unit_head_or_spouse", period)
            count = tax_unit.sum(qualifying & ~filer) + tax_unit.any(qualifying & filer)
            capped_eligible_people = where(
                tax_unit.any(excluded_child | turned_thirteen),
                min_(count, p_cdcc.eligibility.max),
                capped_eligible_people,
            )

        total_max_amount = p_or.cap * capped_eligible_people
        capped_eligible_expenses = min_(expenses, total_max_amount)

        return min_(
            capped_eligible_expenses,
            tax_unit("min_head_spouse_earned", period),
        )
