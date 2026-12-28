from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import has_input


def passes_part_a(spm_unit, period, recognizable_needs):
    """Whether an applicant has unmet need after 1/3 comes off the earnings.

    Part A of the recognizable needs test is in the Texas Works Handbook
    (A-1341 and A-1425.2) and on Form H1101, step 4: earnings after the work
    expense, less 1/3, less dependent care, plus unearned income. Income equal
    to 25% of budgetary needs leaves no unmet need. C-111 prints that amount in
    whole dollars, and income above the printed amount doesn't pass either: $231
    for two parents and two children, where 25% is $231.25.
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
    if supplied_countable_income:
        earned_income = spm_unit("tx_tanf_countable_income", period)
        income = earned_income
    else:
        earned_income = spm_unit(
            "tx_tanf_part_a_earned_income_after_disregard_person", period
        )
        dependent_care = spm_unit("tx_tanf_dependent_care_deduction", period)
        unearned_income = spm_unit("tx_tanf_countable_unearned_income", period)
        income = max_(earned_income - dependent_care, 0) + unearned_income
    # Each part is stored in single precision. Adding them can put income of
    # exactly a limit up to two storage steps of the largest part off it.
    largest = max_(recognizable_needs, earned_income).astype(np.float32)
    tolerance = 2 * np.spacing(largest).astype(float)
    printed_amount = np.floor(recognizable_needs + 0.5)
    return (income < recognizable_needs - tolerance) & (
        income <= printed_amount + tolerance
    )


class tx_tanf_recognizable_needs_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Texas TANF recognizable needs test"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-408",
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
        applicant_passes = passes_part_a(spm_unit, period, recognizable_needs)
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
        applicant_passes = passes_part_a(spm_unit, period, budgetary_needs * p.rate)
        return where(is_continuing_recipient, recipient_passes, applicant_passes)
