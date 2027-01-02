from policyengine_us.model_api import *
from numpy import ceil
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.mn.tax.income.credits.plan_529.mn_529_contribution_credit import (
    own_dependents,
)


class mn_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota exemptions amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_21_0.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_22.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2024-02/m1-inst-22.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.0121",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
        # 2018 Form M1 instructions, Worksheet for Line 5
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_18.pdf#page=11",
        # 2026 Form M1 instructions, Line 5 and Worksheet for Line 5.
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1-inst-26_1.pdf#page=14",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Minn. Stat. 290.0121, subd. 1 counts dependents as defined in IRC
        # 151 and 152. Under IRC 152(b)(1), a filer whom another taxpayer can
        # claim as a dependent is treated as having no dependents, so line 5
        # of Form M1 stays blank.
        claimable_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(claimable_filer, 0, tax_unit("tax_unit_dependents", period))
        if period.start.year >= 2019:
            # A child's lone role entry can make a filing spouse look dependent.
            person = tax_unit.members
            extra = tax_unit.sum(
                person("is_tax_unit_dependent", period)
                & ~own_dependents(tax_unit, period)
            )
            # Without an entered status a missed spouse leaves the return as
            # head of household, so keep the earlier exemption. A return has
            # at most two filers.
            status = tax_unit("filing_status", period)
            statuses = status.possible_values
            filing_together = (status == statuses.JOINT) | (
                reported(tax_unit, "filing_status", period)
                & (status == statuses.SEPARATE)
            )
            missed_filers = max_(
                0, 2 - tax_unit.sum(person("is_tax_unit_head_or_spouse", period))
            )
            extra = where(filing_together, min_(extra, missed_filers), 0)
            dependents = where(
                reported(tax_unit, "tax_unit_dependents", period),
                dependents,
                max_(0, dependents - extra),
            )
        p = parameters(period).gov.states.mn.tax.income.exemptions
        # Through 2018 each filer whom nobody else can claim counted too (2018
        # worksheet for line 5, steps 1 and 2).
        filers = p.filers_included * tax_unit(
            "head_spouse_count_not_dependent_elsewhere", period
        )
        exemptions = p.amount * (dependents + filers)
        # limit exemptions if federal AGI is above a threshold
        agi = tax_unit("adjusted_gross_income", period)
        filing_status = tax_unit("filing_status", period)
        excess_agi = max_(0, agi - p.agi_threshold[filing_status])
        steps = ceil(excess_agi / p.agi_step_size[filing_status])
        offset_fraction = p.agi_step_fraction * steps
        offset = offset_fraction * exemptions
        return max_(0, exemptions - offset)
