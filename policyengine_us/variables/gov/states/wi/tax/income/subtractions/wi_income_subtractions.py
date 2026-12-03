from policyengine_us.model_api import *


class wi_income_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin subtractions from federal adjusted gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleSB.pdf",
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleSB-inst.pdf",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleSBf.pdf",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleSB-Inst.pdf",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleSB-inst.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.subtractions
        total_subtractions = tax_unit_non_dep_add(tax_unit, period, p.sources)
        # Prevent negative subtractions from acting as additions
        other_subtractions = max_(0, total_subtractions)
        # The medical care insurance subtraction is limited to income left
        # after the other subtractions, so it is computed from them and
        # added here rather than listed in p.sources.
        medical_care_insurance = tax_unit(
            "wi_medical_care_insurance_subtraction", period
        )
        return other_subtractions + medical_care_insurance
