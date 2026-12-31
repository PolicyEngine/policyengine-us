from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._filers import (
    filers_marked_as_dependents,
    missed_dependents,
)


class nm_deduction_for_certain_dependents(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico deduction for certain dependents"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503892/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcATgBMASgA0ybKUIQAiokK4AntADkW6REJhcCFWs069BoyADKeUgCFNAJQCiAGRcA1AIIA5AMIu0qRgAEbQpOySkkA",
        # 2019 HB6, section 15(A): "the number of dependents claimed on the
        # taxpayer's return".
        "https://www.nmlegis.gov/Sessions/19%20Regular/final/HB0006.pdf#page=41",
    )
    defined_for = "nm_deduction_for_certain_dependents_eligible"

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.states.nm.tax.income.deductions.certain_dependents
        # The law 7-2-39(D) defines dependents as those from IRC 152.
        # IRC 152 refers to all dependents.
        # https://www.law.cornell.edu/uscode/text/26/152
        # IRC 152(b)(1): a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has no dependents.
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(dependent_filer, 0, tax_unit("tax_unit_dependents", period))
        # New Mexico reduces the number of claimable dependents by one.
        countable_dependents = max_(dependents - 1, 0)
        amount_per_dependent = p.amount[filing_status]
        deduction = amount_per_dependent * countable_dependents
        # A filer isn't a dependent "claimed on the taxpayer's return" (2019
        # HB6, section 15(A)), but the model marks some as dependents, such as
        # a minor who files their own return. Leave them out where the rest of
        # the return is settled. Elsewhere, their capital gains deduction only
        # takes the place of what they add here: the model leaves out their
        # credits, so their state tax is too high and must not rise.
        marked, settled = filers_marked_as_dependents(tax_unit, period, parameters)
        missed = missed_dependents(tax_unit, period, parameters, marked, settled)
        dependents = dependents + where(dependent_filer, 0, tax_unit.sum(missed))
        without_filers = amount_per_dependent * max_(
            dependents - tax_unit.sum(marked) - 1, 0
        )
        gains_deduction = tax_unit("nm_net_capital_gains_deduction", period)
        return where(
            settled, without_filers, max_(without_filers, deduction - gains_deduction)
        )
