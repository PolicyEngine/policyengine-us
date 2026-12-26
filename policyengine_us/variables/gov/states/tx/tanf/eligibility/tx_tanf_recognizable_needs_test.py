from policyengine_us.model_api import *


def passes_quarter_of_needs(spm_unit, period, countable_income, recognizable_needs):
    """§ 372.402 and § 372.408(a)(2), in force since September 1, 2009: countable income
    of recipients and applicants may equal the recognizable needs amount.

    It does not pass at the amount in a home where the entries leave a family relation
    open, because the income may count differently by law.
    """
    return where(
        spm_unit("tx_tanf_has_unsettled_income", period),
        countable_income < recognizable_needs,
        countable_income <= recognizable_needs,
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
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/laws-regulations/forms/H1101/H1101.pdf#page=3",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        p = parameters(period).gov.states.tx.tanf.needs_standard

        recognizable_needs = budgetary_needs * p.recognizable_needs.rate

        return passes_quarter_of_needs(
            spm_unit, period, countable_income, recognizable_needs
        )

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
        # amount, a whole number of dollars. Income keeps its fractions of a cent,
        # so any fraction above the amount fails.
        recipient_passes = countable_income <= recognizable_needs

        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        applicant_passes = passes_quarter_of_needs(
            spm_unit, period, countable_income, budgetary_needs * p.rate
        )
        return where(is_continuing_recipient, recipient_passes, applicant_passes)
