from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.tx.tanf.eligibility.tx_tanf_recognizable_needs_test import (
    annual_deduction,
    cents,
    gross_annual_cents,
    unearned_annual_cents,
)

RECIPIENT_MONTHS = 4


def printed_limit(spm_unit, month, parameters):
    """The recognizable needs amount of C-111, a quarter of budgetary needs
    in whole dollars, plus $43 for each person beyond 15."""
    p = parameters(month).gov.states.tx.tanf.needs_standard
    extra = max_(spm_unit("tx_tanf_assistance_unit_size", month) - 15, 0)
    needs = spm_unit("tx_tanf_budgetary_needs", month).astype(float)
    table = needs - extra * p.budgetary_needs.additional_person
    printed = np.floor(table * p.recognizable_needs.rate + 0.5)
    return printed + extra * p.recognizable_needs.additional_person


def own_bar(person, month, before):
    name = "tx_tanf_disregard_unavailable"
    entered = reported(person, name, month)
    return where(entered, person(name, month), before) if entered.any() else before


def part_b(spm_unit, month, parameters, used, bar):
    """Part B of the recognizable needs test (Form H1101, step 4).

    `used` counts each worker's earlier paid months with the 90% deduction.
    Returns who has the deduction this month and the unit's adjusted income
    in dollars. The amounts are added in annual cents, as in Part A.
    """
    p = parameters(month).gov.states.tx.tanf.income
    person = spm_unit.members
    scale = MONTHS_IN_YEAR * 100
    gross = gross_annual_cents(
        person, month, "tx_tanf_gross_earned_income", p.sources.earned
    )
    net = max_(gross - p.deductions.work_expense * scale, 0)
    d = p.disregards
    barred = person("tx_tanf_disregard_unavailable", month) | bar
    deducts = (net > 0) & ~barred & (used < d.continuing_recipient_months)
    deduction = min_(
        net * d.continuing_recipient_rate, d.continuing_recipient_cap * scale
    )
    earned = spm_unit.sum(net - where(deducts, deduction, 0))
    care = annual_deduction(
        spm_unit("tx_tanf_dependent_care_deduction", month),
        spm_unit("childcare_expenses", month) + spm_unit("care_expenses", month),
        cents(spm_unit("childcare_expenses", month.this_year))
        + spm_unit.sum(cents(person("care_expenses", month.this_year))),
    )
    other = unearned_annual_cents(spm_unit, month, p)
    income = (max_(earned - care, 0) + other) / scale
    return deducts, np.round(income, 6)


class tx_tanf_four_month_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas TANF grant with the 90% deduction in the first four paid months of the year"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-1505",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/laws-regulations/forms/H1101/H1101.pdf#page=3",
    )

    def formula_2016_01_01(spm_unit, period, parameters):
        # One loop from January to this month. A formula that asks itself
        # about the month before can go too deep for the engine.
        used = np.zeros(spm_unit.members.count)
        last_paid = np.full(spm_unit.count, -np.inf)
        months = period.this_year.get_subperiods(MONTH)
        bar = np.zeros(spm_unit.members.count, dtype=bool)
        for back in range((months[0].start.year - 2015) * MONTHS_IN_YEAR - 9, 0, -1):
            bar = own_bar(spm_unit.members, months[0].offset(-back), bar)
        for number, month in enumerate(months[: period.start.month]):
            bar = own_bar(spm_unit.members, month, bar)
            deducts, income = part_b(spm_unit, month, parameters, used, bar)
            limit = printed_limit(spm_unit, month, parameters)
            # § 372.408(a)(1): the applicant's tests are for families without
            # TANF "during the four months before". The loop knows the months
            # that it has paid itself.
            recipient = number - last_paid <= RECIPIENT_MONTHS
            eligible = spm_unit("tx_tanf_eligible", month) | (
                recipient
                & spm_unit("tx_tanf_has_qualifying_child", month)
                & spm_unit("tx_tanf_resources_eligible", month)
            )
            paid = eligible & (income <= limit)
            last_paid = where(paid, number, last_paid)
            used = used + (deducts & spm_unit.project(paid))
        # The last turn of the loop was this month.
        grant = spm_unit("tx_tanf_payment_standard", period) - np.floor(income)
        minimum = parameters(period).gov.states.tx.tanf.minimum_grant
        return where(paid, max_(grant, minimum), 0)
