from policyengine_us.model_api import *


class ok_federal_eitc_phase_out_rate(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal EITC phase-out rate for the Oklahoma EITC computation"
    unit = "/1"
    definition_period = YEAR
    reference = (
        # 68 O.S. 2357.43
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # 2026 Form 511-EIC, worksheet and the 2020 EIC table
        # PDF pages 2, 5, 8
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-EIC.pdf#page=2",
    )
    defined_for = StateCode.OK
    documentation = """
    Federal EITC phase-out rate using FROZEN 2020 parameters.

    The phase-out rate determines how quickly the EITC reduces as income
    exceeds the phase-out start threshold. The reduction equals:
    phase_out_rate * (income - phase_out_start)

    2020 Phase-out rates by number of children:
    - 0 children: 7.65%
    - 1 child: 15.98%
    - 2 children: 21.06%
    - 3+ children: 21.06%

    Example: Single filer with 1 child and $30,000 income
    - Phase-out start: $19,330
    - Phase-out rate: 15.98%
    - Excess income: $30,000 - $19,330 = $10,670
    - Reduction: $10,670 * 0.1598 = $1,705
    """

    def formula(tax_unit, period, parameters):
        # Use FROZEN 2020 parameters per Oklahoma statute
        eitc = parameters("2020-01-01").gov.irs.credits.eitc
        num_children = tax_unit("eitc_child_count", period)
        return eitc.phase_out.rate.calc(num_children)
