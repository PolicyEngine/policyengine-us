from policyengine_us.model_api import *


class mi_healthy_michigan_contribution(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan Healthy Michigan Plan annual contribution"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://www.medicaid.gov/Medicaid-CHIP-Program-Information/By-Topics/Waivers/1115/downloads/mi/Healthy-Michigan/mi-healthy-michigan-waiver-amend-req-11082013.pdf#page=13",
        "https://www.michigan.gov/healthymiplan",
        "https://www.legislature.mi.gov/documents/2017-2018/publicact/htm/2018-PA-0208.htm",
        "https://www.michigan.gov/-/media/Project/Websites/mdhhs/Folder2/Folder94/Folder1/Folder194/MSA_19-35.pdf?rev=51078295611b46e582b6fa8a8efc04b0#page=15",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.healthy_michigan.contribution
        if not p.active:
            return 0

        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        in_income_range = (income_level > p.income_threshold.lower) & (
            income_level <= p.income_threshold.upper
        )
        # Historical MCL 400.105d(1)(e) requires contributions from enrollees.
        has_enrolled_healthy_michigan_adult = tax_unit.any(
            tax_unit.members("is_mi_healthy_michigan_adult", period)
            & tax_unit.members("medicaid_enrolled", period)
        )
        medicaid_magi = tax_unit("medicaid_magi", period)
        return where(
            in_income_range & has_enrolled_healthy_michigan_adult,
            medicaid_magi * p.rate,
            0,
        )
