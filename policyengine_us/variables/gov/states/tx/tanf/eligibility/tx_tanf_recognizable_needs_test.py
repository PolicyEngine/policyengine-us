from policyengine_us.model_api import *


class tx_tanf_recognizable_needs_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Texas TANF recognizable needs test"
    definition_period = MONTH
    reference = (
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

        return countable_income < recognizable_needs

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
        # Adding separately stored income components can put an exact
        # one-cent gap one storage step over the A-1341 income limit.
        limit = (recognizable_needs - chart.minimum_unmet_need).astype(
            countable_income.dtype
        )
        tolerance = min_(np.spacing(limit), chart.minimum_unmet_need / 2)
        recipient_passes = countable_income <= limit.astype(float) + tolerance

        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        applicant_passes = countable_income < budgetary_needs * p.rate
        return where(is_continuing_recipient, recipient_passes, applicant_passes)
