from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.meets_irc_152_dependent_tests import (
    passes_irc_152_tests,
)


class exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Exemptions"
    definition_period = YEAR
    documentation = "Personal exemptions amount after phase-out"
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/151#d_3_A",
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_B",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partI-sec68.htm",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2017.pdf#page=41",
    )

    def formula(tax_unit, period, parameters):
        # calculate exemptions amount before phase-out
        count = tax_unit("exemptions_count", period)
        p = parameters(period).gov.irs.income.exemption
        if not p.suspended:
            person = tax_unit.members
            failing = person("is_tax_unit_dependent", period) & ~passes_irc_152_tests(
                person, period, parameters
            )
            own = tax_unit("head_spouse_count_not_dependent_elsewhere", period)
            # An entered count or a reform may already exclude dependents.
            count = count - min_(tax_unit.sum(failing), max_(0, count - own))
        per_exemption = 0 if p.suspended else p.amount
        amount = count * per_exemption
        # Section 151(d)(3) phases exemptions out above the applicable amount
        # in effect under section 68(b), which also limits itemized deductions.
        filing_status = tax_unit("filing_status", period)
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        applicable_amount = limitation.applicable_amount[filing_status]
        agi = tax_unit("adjusted_gross_income", period)
        excess_agi = max_(0, agi - applicable_amount)
        phase_out_step_size = p.phase_out.step_size[filing_status]
        steps = np.ceil(excess_agi / phase_out_step_size)
        phase_out_fraction = steps * p.phase_out.rate
        return max_(0, amount * (1 - phase_out_fraction))
