from policyengine_us.model_api import *


class exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Exemptions"
    definition_period = YEAR
    documentation = "Personal exemptions amount after phase-out"
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/pdf/USCODE-2024-title26-subtitleA-chap1-subchapB-partV-sec151.pdf",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2017.pdf#page=41",
    )

    def formula(tax_unit, period, parameters):
        # calculate exemptions amount before phase-out
        exemptions = tax_unit("exemptions_count", period)
        p = parameters(period).gov.irs.income.exemption
        per_exemption = 0 if p.suspended else p.amount
        amount = exemptions * per_exemption
        # calculate exemptions amount after phase-out
        filing_status = tax_unit("filing_status", period)
        phase_out_start_agi = p.phase_out.start[filing_status]
        agi = tax_unit("adjusted_gross_income", period)
        excess_agi = max_(0, agi - phase_out_start_agi)
        phase_out_step_size = p.phase_out.step_size[filing_status]
        steps = np.ceil(excess_agi / phase_out_step_size)
        phase_out_fraction = steps * p.phase_out.rate
        return max_(0, amount * (1 - phase_out_fraction))
