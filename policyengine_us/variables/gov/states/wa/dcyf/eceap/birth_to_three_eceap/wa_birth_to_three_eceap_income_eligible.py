from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_income_eligible import (
    eceap_income_and_basis,
    eceap_income_at_or_below,
)


class wa_birth_to_three_eceap_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Income-eligible for Washington Birth to Three ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "Through June 2024 use the ordinary unit assessment. From July 2024 "
        "apply care rules first, then verified applicant cents with the "
        "applicant's size, then shared cents or annual totals with unit size. "
        "Named parents need a settled family count. Itemized prior income "
        "supersedes the unit's prior total only for a named family that isn't "
        "the whole unit. A reported "
        "size alone leaves the unit together. "
        "Monthly application income test using the same income lookback and "
        "care arrangement rules as preschool ECEAP. The Birth to Three income "
        "limit uses FPG through June 2026 and SMI beginning July 2026. The model "
        "carries forward the shared Birth-5 family assessment with subsequent "
        "DCYF care grant updates."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.578",
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=8",
        # PDF pages 49-50.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2024-25-ECEAP-Performance-Standards.pdf#page=49",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/State-Median-Income-Chart.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Birth to Three uses its own FPG/SMI toggle: 130% FPL until
        # 2026-07-01, then 50% SMI. Standard ECEAP transitions on 2025-07-01,
        # so we cannot share the parent toggle.
        p = parameters(period).gov.states.wa.dcyf.eceap.birth_to_three_eceap
        income, basis, has_exact_income = eceap_income_and_basis(
            person, period, parameters, p.uses_fpg, birth_to_three=True
        )
        if p.uses_fpg:
            # Candidate: us-wa:eceap-2024-25-income-basis
            threshold = basis * p.income.fpg_rate
        else:
            threshold = basis * p.income.smi_rate
        return eceap_income_at_or_below(income, threshold, has_exact_income)
