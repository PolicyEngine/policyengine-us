from policyengine_us.model_api import *


class wa_eceap_family_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington ECEAP family income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=110-425-0080",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=45",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=49",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=49",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        income = add(spm_unit, period, p.income_sources)
        person = spm_unit.members
        adult_social_security = spm_unit.sum(
            where(person("is_child", period), 0, person("social_security", period))
        )
        support_paid = add(spm_unit, period, ["child_support_expense"])
        return max_(income + adult_social_security - support_paid, 0)
