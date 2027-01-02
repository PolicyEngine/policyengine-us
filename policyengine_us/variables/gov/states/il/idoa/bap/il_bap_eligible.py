from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


def original_entries(person, period):
    """Keep each person's explicit annual entries before Core fills empty cells."""
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows or person.count % len(rows):
        return [{}] * person.count
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )
    year = period.start.year
    scalar = default and to_period(default).start.year == year
    entries = []
    for row in rows.values():
        annual = {}
        for name, value in row.items():
            if isinstance(value, dict):
                value = value.get(str(year), value.get(year))
            elif not scalar:
                continue
            if value is not None:
                annual[PRE_RESPONSE_INPUTS.get(name, name)] = value
        entries.append(annual)
    return entries * (person.count // len(rows))


def prior_income_records(current, prior, parameters):
    # Require a prior income source for each filer and coverage of every
    # reported current source. A support answer is never an income record.
    sources = {
        PRE_RESPONSE_INPUTS.get(name, name)
        for name in parameters.gov.irs.gross_income.sources
    }
    sources.update(
        {
            "employment_income_before_lsr",
            "adjusted_gross_income_person",
            "social_security",
            "railroad_benefits",
            "tax_exempt_interest_income",
            "total_unemployment_compensation",
            "social_security_retirement",
            "social_security_disability",
            "social_security_survivors",
            "social_security_dependents",
            "pension_income",
            "qualified_dividend_income",
            "non_qualified_dividend_income",
            "long_term_capital_gains_before_response",
            "short_term_capital_gains",
        }
    )

    def complete(now, old):
        # Components (for example private pensions) can also be reported
        # instead of a modeled aggregate. Don't drop an unmatched component.
        missing = now.keys() - old.keys()
        return bool(old.keys() & sources) and not any(
            name in sources
            or name.endswith(
                ("_income", "_compensation", "_distributions", "_benefits")
            )
            for name in missing
        )

    return np.array([complete(now, old) for now, old in zip(current, prior)])


def dollars(person, name, period):
    # Recover representable cents before adding sources or inverting IRC 86.
    return round_(person(name, period).astype(np.float64), 2)


def taxed_benefits_in_agi(person, period, parameters, benefits, agi):
    """The Social Security that a dependent's own federal AGI already holds.

    26 USC 86 figures it from the income without it. This solves the same
    rule for the taxed part when only the AGI is known.
    """
    p = parameters(period).gov.irs.social_security.taxability
    alone = ~person("dependent_lives_with_spouse", period)
    base = p.threshold.base.main["SINGLE"] * alone
    adjusted_base = p.threshold.adjusted_base.main["SINGLE"] * alone
    # IRC 85(c) and 86(b)(2): restore excluded 2020 compensation only
    # for federal combined income. Assume 320 ILCS 25/3.07 retains the
    # exclusion in the AGI from which Illinois starts.
    excluded = max_(
        0,
        dollars(person, "total_unemployment_compensation", period)
        - dollars(person, "taxable_unemployment_compensation", period),
    )
    combined = (
        agi
        + excluded
        + dollars(person, "tax_exempt_interest_income", period)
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
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.05a",
        "https://uscode.house.gov/us/usc/t26/s85/",
        "https://uscode.house.gov/us/usc/t26/s86/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.idoa.bap
        age = person("age", period)

        senior = age >= p.senior_age_threshold
        disabled = person("is_permanently_and_totally_disabled", period)
        can_claim = senior | (disabled & (age >= p.disabled))
        additional_resident = person("is_il_bap_qualified_additional_resident", period)
        dependent = person("is_tax_unit_dependent", period)

        current = original_entries(person, period)
        prior = [{}] * person.count
        if period.start.year > FIRST_MODELED_YEAR:
            prior = original_entries(person, period.last_year)

        def income_cents(period, entries):
            # Keep the existing income measure for the alternative test when
            # support is uncertain. Include gross benefits once under
            # 320 ILCS 25/3.07(D), (E).
            railroad = dollars(person, "railroad_benefits", period)
            agi = dollars(person, "adjusted_gross_income_person", period)
            social_security = dollars(person, "social_security", period)
            taxable = dollars(person, "taxable_social_security", period)
            income = railroad + social_security + agi - taxable
            # As in Illinois FPP, use the federal AGI calculated for the
            # dependent's own filing test and its matching untaxed benefits.
            # The filer's AGI calculation leaves out the dependent's wages.
            dependent_income = (
                railroad
                + dollars(person, "medicaid_adjusted_gross_income_person", period)
                + dollars(person, "dependent_tax_exempt_social_security", period)
            )
            # Core fills missing people with zero in a supplied array. Keep
            # ambiguous zeros and formula-derived AGI on the dependent path.
            reported_agi = (agi != 0) & has_input_for_period(
                person.simulation, "adjusted_gross_income_person", period
            )
            # Flat inputs have no person rows. Where rows are available,
            # distinguish an explicit zero from a missing array element.
            entered = np.array(
                ["adjusted_gross_income_person" in row for row in entries]
            )
            loss = dollars(person, "net_operating_loss_deduction_person", period)
            income = income + where(reported_agi | entered, 0, loss)
            # taxable_social_security is zero for a dependent, but their own AGI
            # holds the taxed part of the benefits. Don't add that part again.
            equivalent = dollars(
                person, "il_bap_railroad_social_security_equivalent", period
            )
            benefits = max_(social_security, 0) + max_(0, min_(equivalent, railroad))
            supplied = np.array(["taxable_social_security" in row for row in entries])
            counted_twice = where(
                dependent & reported_agi & (taxable == 0) & ~supplied,
                taxed_benefits_in_agi(person, period, parameters, benefits, agi),
                0,
            )
            # Restore excluded interest for claimant and spouse (25/3.07(A)).
            own_income = where(
                dependent & ~reported_agi, dependent_income, income - counted_twice
            ) + dollars(person, "tax_exempt_interest_income", period)
            # Round each person's amount before adding across the household.
            cents = round_(own_income * 100).astype(np.int64)
            alternative_cents = round_(income * 100).astype(np.int64)
            return cents, alternative_cents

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
        half_or_less = share == share.possible_values.HALF_OR_LESS
        for index, row in enumerate(prior):
            answer = row.get("il_bap_support_share")
            if answer in ("HALF_OR_LESS", "MORE_THAN_HALF"):
                half_or_less[index] = answer == "HALF_OR_LESS"
        possible_resident = ~additional_resident & ~half_or_less
        supported = dependent & ~can_claim & possible_resident
        size = claim_total(filer | supported, 1) + person.household.sum(
            additional_resident
        )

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

        def totals(period, entries):
            cents, alternative = income_cents(period, entries)
            household = claim_total(cents * filer, cents)
            return household, household + with_support_unknown(alternative)

        household_income, full_income = totals(period, current)
        records = prior_income_records(current, prior, parameters(period))
        use_prior = claim_total(filer & ~records, ~records) == 0
        if period.start.year > FIRST_MODELED_YEAR and np.any(
            use_prior & can_claim & ~additional_resident
        ):
            # Select whole totals, keeping grant-year membership and limits.
            previous, previous_full = totals(period.last_year, prior)
            household_income = where(use_prior, previous, household_income)
            full_income = where(use_prior, previous_full, full_income)
        income_eligible = (household_income < limit * 100) | (
            full_income < full_limit * 100
        )

        # An additional resident files no separate claim (25/3.05a).
        return can_claim & income_eligible & ~additional_resident
