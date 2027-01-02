from policyengine_us.model_api import *


class az_dependent_tax_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona dependent tax credit"
    unit = USD
    reference = (
        "https://www.azleg.gov/ars/43/01023.htm",
        "https://www.azleg.gov/legtext/54leg/1R/laws/0273.pdf#page=102",
        "https://www.azleg.gov/viewdocument/?docName=https://www.azleg.gov/ars/43/01073-01.htm",
        "https://www.azleg.gov/ars/43/01001.htm",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula_2019(tax_unit, period, parameters):
        person = tax_unit.members
        p = parameters(period).gov.states.az.tax.income.credits.dependent_credit
        # A.R.S. 43-1001(3) gives "dependent" the IRC 152 meaning, and under
        # IRC 152(b)(1) a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has no dependents.
        # The would-be claimant's filing exception (not required to file and
        # filing only for a refund, Publication 501) restores the dependents.
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        claims_parent_or_grandparent_exemption = (
            person("az_parents_grandparents_exemption", period) > 0
        )
        dependent = (
            person("is_tax_unit_dependent", period)
            & ~tax_unit.project(filer_is_dependent)
            & ~claims_parent_or_grandparent_exemption
        )
        age = person("age", period)
        dependent_amount = p.amount.calc(age) * dependent
        amount = tax_unit.sum(dependent_amount)
        income = tax_unit("adjusted_gross_income", period)
        filing_status = tax_unit("filing_status", period)
        reduction_start = p.reduction.start[filing_status]
        excess = max_(income - reduction_start, 0)
        increments = np.ceil(excess / p.reduction.increment)
        reduction_percentage = min_(increments * p.reduction.percentage, 1)
        return amount * (1 - reduction_percentage)
