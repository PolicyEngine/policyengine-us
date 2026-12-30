from policyengine_us.model_api import *


def taxed_benefits_in_agi(person, period, parameters, benefits, agi):
    """The Social Security that a dependent's own federal AGI already holds.

    26 USC 86 figures it from the income without it. This solves the same
    rule for the taxed part when only the AGI is known.
    """
    p = parameters(period).gov.irs.social_security.taxability
    alone = ~person("dependent_lives_with_spouse", period)
    base = p.threshold.base.main["SINGLE"] * alone
    adjusted_base = p.threshold.adjusted_base.main["SINGLE"] * alone
    combined = (
        agi
        + person("tax_exempt_interest_income", period)
        + p.combined_income_ss_fraction * benefits
    )
    first, second = p.rate.base, p.rate.additional
    half = first.benefit_cap * benefits
    lower = min_(half, first.excess * max_(combined - base, 0) / (1 + first.excess))
    bracket = min_(half, second.bracket * (adjusted_base - base))
    upper = min_(
        second.benefit_cap * benefits,
        (second.excess * (combined - adjusted_base) + bracket) / (1 + second.excess),
    )
    return max_(lower, upper)


class il_bap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Illinois Chicago Department of Aging Benefit Access Program (BAP)"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://ilaging.illinois.gov/benefitsaccess.html",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.07",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.05",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.06",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.idoa.bap
        age = person("age", period)

        senior = age >= p.senior_age_threshold
        disabled = person("is_permanently_and_totally_disabled", period)
        can_claim = senior | (disabled & (age >= p.disabled))
        additional_resident = person("is_il_bap_qualified_additional_resident", period)
        dependent = person("is_tax_unit_dependent", period)

        # Keep the existing income measure for the alternative test when
        # support is uncertain. AGI includes taxable Social Security but no
        # railroad benefits (320 ILCS 25/3.07(D), (E)).
        railroad = person("railroad_benefits", period).astype(np.float64)
        agi = person("adjusted_gross_income_person", period)
        income = (
            railroad
            + person("social_security", period)
            + agi
            - person("taxable_social_security", period)
        )
        # As in Illinois FPP, use the federal AGI calculated for the
        # dependent's own filing test and its matching untaxed benefits.
        # The filer's AGI calculation leaves out the dependent's wages.
        dependent_income = (
            railroad
            + person("medicaid_adjusted_gross_income_person", period)
            + person("dependent_tax_exempt_social_security", period)
        )
        # Core fills missing people with zero in a supplied array. Keep
        # ambiguous zeros and formula-derived AGI on the dependent path.
        reported_agi = (agi != 0) & has_input_for_period(
            person.simulation, "adjusted_gross_income_person", period
        )
        # taxable_social_security is zero for a dependent, but their own AGI
        # holds the taxed part of the benefits. Don't add that part again.
        benefits = max_(person("social_security", period).astype(np.float64), 0)
        counted_twice = where(
            dependent & reported_agi & (person("taxable_social_security", period) == 0),
            taxed_benefits_in_agi(person, period, parameters, benefits, agi),
            0,
        )
        # Restore excluded interest for claimant and spouse (25/3.07(A)).
        own_income = where(
            dependent & ~reported_agi, dependent_income, income - counted_twice
        ) + person("tax_exempt_interest_income", period)
        # Round each person's amount before adding across the household.
        cents = round_(own_income * 100).astype(np.int64)
        alternative_cents = round_(income * 100).astype(np.int64)

        # Include a spouse filing separately without counting a joint filer twice.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        couple = person.marital_unit
        separate = (couple.nb_persons() == 2) & (
            couple.min(tax_unit) != couple.max(tax_unit)
        )

        def claim_total(values, own):
            # A dependent claiming independently never brings in their filer.
            on_return = where(dependent, own, person.tax_unit.sum(values))
            return where(separate, couple.sum(on_return), on_return)

        # Supported dependents on either return and explicit residents raise
        # the limit without contributing income (25/3.05-3.06).
        filer = ~dependent & ~additional_resident
        share = person("il_bap_support_share", period)
        # Only infer residents when support has not been ruled out.
        possible_resident = ~additional_resident & (
            share != share.possible_values.HALF_OR_LESS
        )
        supported = dependent & ~can_claim & possible_resident
        size = claim_total(filer | supported, 1) + person.household.sum(
            additional_resident
        )
        household_income = claim_total(cents * filer, cents)

        # Support is uncertain for dependents who can claim and for minors
        # on their own return. Test once without the whole group and once
        # with both their size and income. Never count a claimant twice.
        uncertain = dependent & can_claim & possible_resident
        minor = person("is_child", period)
        # A lone minor can be assigned the dependent role by default even
        # though no other filer on that return can claim them.
        unclaimed = (
            minor
            & (~dependent | (person.tax_unit.nb_persons() == 1))
            & ~person("claimed_as_dependent_on_another_return", period)
            & possible_resident
        )

        def with_support_unknown(values):
            others = person.household.sum(values * unclaimed) - claim_total(
                values * unclaimed, values * unclaimed
            )
            return others + claim_total(values * uncertain, 0)

        # 320 ILCS 25/4(a-5) requires income strictly below the limit.
        limit = p.income_limit[min_(size, 3).astype(int)]
        full_size = size + with_support_unknown(np.ones_like(age))
        full_limit = p.income_limit[min_(full_size, 3).astype(int)]
        full_income = household_income + with_support_unknown(alternative_cents)
        income_eligible = (household_income < limit * 100) | (
            full_income < full_limit * 100
        )

        # An additional resident files no separate claim (25/3.05a).
        return can_claim & income_eligible & ~additional_resident
