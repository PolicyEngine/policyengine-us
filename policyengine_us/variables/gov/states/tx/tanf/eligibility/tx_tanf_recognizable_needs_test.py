from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income._stored_countable_income import (
    stored_countable_income,
)


def passes(spm_unit, period, parameters, recognizable_needs, passed_before):
    """§ 372.402 and § 372.408(a)(2), in force since September 1, 2009: countable income
    of recipients and applicants may equal the recognizable needs amount.

    At the amount, a home with tx_tanf_has_unsettled_income keeps its earlier result.
    `passed_before` gives that from the 32-bit income and needs.
    """
    countable_income = spm_unit("tx_tanf_countable_income", period)
    at_amount = np.abs(countable_income - recognizable_needs) < 0.001
    stored_income = stored_countable_income(spm_unit, period, parameters)
    earlier_result = passed_before(stored_income, recognizable_needs.astype(np.float32))
    return where(
        at_amount & spm_unit("tx_tanf_has_unsettled_income", period),
        earlier_result,
        countable_income <= recognizable_needs,
    )


def below(income, needs):
    return income < needs


def up_to_storage_error(income, needs):
    # Adding stored amounts can put income of the amount up to two steps over it.
    return income <= needs.astype(np.float64) + 2 * np.spacing(needs)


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
        p = parameters(period).gov.states.tx.tanf.needs_standard

        recognizable_needs = budgetary_needs * p.recognizable_needs.rate

        return passes(spm_unit, period, parameters, recognizable_needs, below)

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tanf.needs_standard.recognizable_needs
        size = spm_unit("tx_tanf_assistance_unit_size", period)
        caretaker_type = spm_unit("tx_tanf_caretaker_type", period)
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
        recipient_passes = passes(
            spm_unit, period, parameters, recognizable_needs, up_to_storage_error
        )

        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        applicant_passes = passes(
            spm_unit, period, parameters, budgetary_needs * p.rate, below
        )
        return where(is_continuing_recipient, recipient_passes, applicant_passes)
