from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import has_input


def cents(amount):
    """Recover cents only if they round-trip through the stored precision."""
    value = amount.astype(float) * 100
    rounded = np.rint(value)
    return where((rounded / 100).astype(amount.dtype) == amount, rounded, value)


def gross_annual_cents(person, period, variable, sources):
    # Each listed income source is annual. Restore cents before adding sources
    # or workers. A separately supplied monthly gross takes precedence.
    gross = person(variable, period)
    annual = 0
    for source in sources:
        annual = annual + cents(person(source, period.this_year))
    return where(
        gross == add(person, period, sources),
        annual,
        cents(gross) * MONTHS_IN_YEAR,
    )


def annual_deduction(deduction, monthly, annual_cents):
    # An uncapped deduction can retain a fractional monthly share. A cap or
    # a separately supplied deduction is already a monthly amount.
    return where(
        deduction == monthly.astype(deduction.dtype),
        annual_cents,
        cents(deduction) * MONTHS_IN_YEAR,
    )


def unearned_annual_cents(spm_unit, period, p):
    person = spm_unit.members
    gross = gross_annual_cents(
        person, period, "tx_tanf_gross_unearned_income", p.sources.unearned
    )
    deduction = spm_unit("tx_tanf_child_support_deduction", period)
    countable = spm_unit("tx_tanf_countable_unearned_income", period)
    # Preserve a supplied net amount when it differs from the components.
    monthly = spm_unit("tx_tanf_gross_unearned_income", period)
    calculated = max_(monthly - deduction, 0).astype(countable.dtype)
    support = annual_deduction(
        deduction,
        spm_unit("child_support_received", period),
        spm_unit.sum(cents(person("child_support_received", period.this_year))),
    )
    net = max_(spm_unit.sum(gross) - support, 0)
    return where(countable == calculated, net, cents(countable) * MONTHS_IN_YEAR)


def passes_part_a(spm_unit, period, recognizable_needs, tanf, chart_limit=None):
    """Whether an applicant has unmet need after 1/3 comes off the earnings.

    Part A of the recognizable needs test is in the Texas Works Handbook
    (A-1341 and A-1425.2) and on Form H1101, step 4: earnings after the work
    expense, less 1/3, less dependent care, plus unearned income. Income equal
    to 25% of budgetary needs leaves no unmet need. C-111 prints that amount in
    whole dollars, and income above the printed amount doesn't pass either: $231
    for two parents and two children, where 25% is $231.25. For a parent and
    child the quarter is $162.50 and the published limit is $163.
    """
    # Honor supplied values along the countable-income calculation.
    supplied_countable_income = any(
        has_input(spm_unit.simulation, variable, period)
        for variable in (
            "tx_tanf_countable_income",
            "tx_tanf_countable_earned_income",
            "tx_tanf_earned_income_after_disregard_person",
        )
    )
    # C-111 adds $43 per extra person, not a quarter of the $173 increment.
    printed_amount = np.floor(recognizable_needs + 0.5)
    if period.start.date >= date(2023, 10, 1):
        size = spm_unit("tx_tanf_assistance_unit_size", period)
        needs = tanf.needs_standard
        if chart_limit is None:
            extra = max_(size - 15, 0)
            base = recognizable_needs - (
                extra
                * needs.budgetary_needs.additional_person
                * needs.recognizable_needs.rate
            )
            chart_limit = (
                np.floor(base + 0.5)
                + extra * needs.recognizable_needs.additional_person
            )
        printed_amount = where(size > 15, chart_limit, printed_amount)

    scale = MONTHS_IN_YEAR * 100
    quarter = recognizable_needs.astype(float) * scale
    ceiling = printed_amount.astype(float) * scale
    if supplied_countable_income:
        income = cents(spm_unit("tx_tanf_countable_income", period)) * MONTHS_IN_YEAR
        return (income < quarter) & (income <= ceiling)

    p = tanf.income
    person = spm_unit.members
    gross = gross_annual_cents(
        person, period, "tx_tanf_gross_earned_income", p.sources.earned
    )
    net = max_(gross - p.deductions.work_expense * scale, 0)
    care = annual_deduction(
        spm_unit("tx_tanf_dependent_care_deduction", period),
        spm_unit("childcare_expenses", period) + spm_unit("care_expenses", period),
        cents(spm_unit("childcare_expenses", period.this_year))
        + spm_unit.sum(cents(person("care_expenses", period.this_year))),
    )
    other = unearned_annual_cents(spm_unit, period, p)
    # Compare in thirds of annual cents to avoid rounding the monthly share.
    part_a = max_(2 * spm_unit.sum(net) - 3 * care, 0) + 3 * other
    passes = (part_a < 3 * quarter) & (part_a <= 3 * ceiling)

    # A-1425.3. The earlier parameter series may lack the duration or amount.
    d = p.disregards
    months = getattr(d, "continuing_recipient_months", None)
    rate = getattr(d, "continuing_recipient_rate", None)
    cap = getattr(d, "continuing_recipient_cap", None)
    if months is None or rate is None or cap is None:
        return passes

    used = person("tx_tanf_disregard_months_used", period)
    barred = person("tx_tanf_disregard_unavailable", period) | (used >= months)
    # In hundredths of annual cents, equality passes under § 372.408(a)(2).
    disregard = min_(net * round(rate * 100), cap * scale * 100)
    earnings = spm_unit.sum(net * 100 - where(barred, 0, disregard))
    part_b = max_(earnings - care * 100, 0) + other * 100
    needs_part_b = spm_unit.any(barred & (net > 0))
    return passes & (~needs_part_b | (part_b <= ceiling * 100))


class tx_tanf_recognizable_needs_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Texas TANF recognizable needs test"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-408",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-402",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/laws-regulations/forms/H1101/H1101.pdf#page=3",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        p = parameters(period).gov.states.tx.tanf.needs_standard

        recognizable_needs = budgetary_needs * p.recognizable_needs.rate

        return countable_income < recognizable_needs

    def formula_2015_10_01(spm_unit, period, parameters):
        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        is_continuing_recipient = spm_unit("tx_tanf_is_continuing_recipient", period)
        p = parameters(period).gov.states.tx.tanf.needs_standard

        recognizable_needs = budgetary_needs * p.recognizable_needs.rate
        recipient_passes = countable_income < recognizable_needs
        # A-1425.2 changes this test alone, not the grant's earnings deduction.
        for months_ago in range(1, 5):
            month = period.offset(-months_ago)
            is_continuing_recipient = (
                is_continuing_recipient
                | spm_unit("is_tanf_enrolled", month)
                | spm_unit("receives_tanf", month)
            )
        applicant_passes = passes_part_a(
            spm_unit, period, recognizable_needs, parameters(period).gov.states.tx.tanf
        )
        return where(is_continuing_recipient, recipient_passes, applicant_passes)

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tanf.needs_standard.recognizable_needs
        size = spm_unit("tx_tanf_assistance_unit_size", period)
        caretaker_type = spm_unit("tx_tanf_caretaker_type", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        is_continuing_recipient = spm_unit("tx_tanf_is_continuing_recipient", period)

        chart = p.chart
        listed_size = min_(size, chart.max_listed_size)
        additional_people = max_(size - chart.max_listed_size, 0)
        recognizable_needs = (
            chart.amount[caretaker_type][listed_size]
            + additional_people * p.additional_person
        )
        # § 372.408(a)(2): countable income may equal the recognizable needs
        # amount. Adding separately stored income components can put income of
        # exactly that amount up to two storage steps over it.
        limit = recognizable_needs.astype(countable_income.dtype)
        tolerance = 2 * np.spacing(limit)
        recipient_passes = countable_income <= limit.astype(float) + tolerance

        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        applicant_passes = passes_part_a(
            spm_unit,
            period,
            budgetary_needs * p.rate,
            parameters(period).gov.states.tx.tanf,
            recognizable_needs,
        )
        return where(is_continuing_recipient, recipient_passes, applicant_passes)
