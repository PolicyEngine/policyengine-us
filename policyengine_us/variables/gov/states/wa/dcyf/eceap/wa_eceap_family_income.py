from policyengine_us.model_api import *


class wa_eceap_family_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington ECEAP family income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Annual countable income for the ECEAP family represented by the SPM "
        "unit, using the standards in effect at the start of the year. "
        "The family may have lived in another state in its income year."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=110-425-0080",
        # PDF pages 44-45
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        # PDF pages 48-49
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        # PDF pages 48-49
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=8",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        income = add(spm_unit, period, p.income_sources)
        person = spm_unit.members
        parent_or_guardian = person("wa_eceap_is_parent_or_guardian", period)
        social_security = spm_unit.sum(
            where(parent_or_guardian, person("social_security", period), 0)
        )
        support_paid = spm_unit.sum(
            where(
                parent_or_guardian,
                max_(person("wa_eceap_child_support_paid", period), 0),
                0,
            )
        )

        # PAO-44(2)(b) uses only the applicable payments for the child in care.
        kinship_care = person("wa_eceap_kinship_care", period)
        kinship_sources = p.kinship_care_income_sources
        kinship_income = (
            add(person, period, kinship_sources) if len(kinship_sources) else 0
        )
        return where(
            spm_unit.any(kinship_care),
            spm_unit.sum(where(kinship_care, kinship_income, 0)),
            income + social_security - support_paid,
        )
