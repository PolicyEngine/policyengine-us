from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.expense.retirement._roth_ira_phaseout import (
    roth_ira_phaseout_fraction,
    roth_ira_phaseout_range,
    roth_ira_phased_limit,
)


class roth_ira_contributions(Variable):
    value_type = float
    entity = Person
    label = "Roth IRA contributions"
    unit = USD
    documentation = (
        "Roth IRA contributions after applying the combined traditional "
        "and Roth IRA contribution limit. If desired IRA contributions exceed "
        "the limit, PolicyEngine scales them proportionally. From 2026, the "
        "Roth IRA modified adjusted gross income limit caps the resulting Roth "
        "amount. Excluded Medicaid waiver wages do not provide taxable "
        "compensation for Roth contributions."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s219/#c",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.law.cornell.edu/uscode/text/26/219#b",
        "https://www.law.cornell.edu/uscode/text/26/408A#c_2",
        "https://www.law.cornell.edu/uscode/text/26/408A#c_3",
        "https://www.ecfr.gov/current/title-26/chapter-I/subchapter-A/part-1/section-1.408A-3",
        # PDF pages 4-5.
        "https://www.irs.gov/pub/irs-drop/n-25-67.pdf#page=4",
        "https://www.irs.gov/pub/irs-drop/n-26-66.pdf#page=4",
        # Worksheet 2-2.
        "https://www.irs.gov/pub/irs-pdf/p590a.pdf#page=43",
    )

    def formula(person, period, parameters):
        desired = person("roth_ira_contributions_desired", period)
        scale = person("ira_contribution_scale", period)
        contribution = desired * scale
        if not np.any(contribution > 0):
            return contribution
        excluded = person("excluded_medicaid_waiver_payments", period)
        if not np.any(excluded > 0):
            return contribution
        excluded = excluded * ~reported(person, "ira_compensation", period)
        taxable = max_(0, person("ira_compensation", period) - excluded)
        traditional = max_(0, person("traditional_ira_contributions", period))
        room = max_(0, taxable - traditional)
        # Section 219(c) lets joint filers use the other spouse's unused
        # compensation after both types of contributions.
        unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period)
        spare = max_(0, room - contribution) * filer
        room = room + unit("tax_unit_is_joint", period) * filer * (
            unit.sum(spare) - spare
        )
        return where(unit.sum(excluded) > 0, min_(contribution, room), contribution)

    def formula_2026(person, period, parameters):
        contribution = roth_ira_contributions.formula(person, period, parameters)
        if not np.any(contribution > 0):
            return contribution
        phase_out = parameters(
            period
        ).gov.irs.gross_income.retirement_contributions.roth_ira.phase_out
        end, width = roth_ira_phaseout_range(person, period, phase_out)
        fraction = roth_ira_phaseout_fraction(
            person("roth_ira_magi", period), end, width
        )
        limit = person("ira_contribution_limit", period)
        cap = roth_ira_phased_limit(limit, fraction, phase_out)
        return min_(contribution, cap)
