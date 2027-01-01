from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from numpy import ceil


def create_mn_dependent_exemption() -> Reform:
    class mn_exemptions(Variable):
        value_type = float
        entity = TaxUnit
        label = "Minnesota exemptions amount"
        unit = USD
        definition_period = YEAR
        reference = (
            "https://www.revisor.mn.gov/statutes/cite/290.0121",
            "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_18.pdf#page=11",
            "https://www.revenue.state.mn.us/sites/default/files/2026-10/m1-inst-25.pdf#page=14",
        )
        defined_for = StateCode.MN

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.mn.dependent_exemption
            p_baseline = parameters(period).gov.states.mn.tax.income.exemptions

            person = tax_unit.members
            # As in the baseline: under IRC 152(b)(1), a filer whom another
            # taxpayer can claim as a dependent claims no dependents.
            claimable_filer = tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception",
                period,
            )
            is_dependent = person("is_tax_unit_dependent", period) & ~tax_unit.project(
                claimable_filer
            )

            # Age gate: when in effect, only dependents under the chosen age
            # receive the re-priced exemption; over-age dependents fall back to
            # the baseline per-dependent amount. Without the age limit, every
            # dependent receives the re-priced amount.
            if p.age_limit.in_effect:
                age = person("age", period)
                eligible = is_dependent & (age < p.age_limit.threshold)
            else:
                eligible = is_dependent
            older = is_dependent & ~eligible

            eligible_count = tax_unit.sum(eligible)
            older_count = tax_unit.sum(older)

            # Pre-phase-out exemption base: young (or all) dependents priced at
            # the reform amount, over-age dependents kept at the baseline amount.
            exemptions = eligible_count * p.amount + older_count * p_baseline.amount
            # M1 line 5 keeps the baseline amount for each eligible filer.
            filers = p_baseline.filers_included * tax_unit(
                "head_spouse_count_not_dependent_elsewhere", period
            )
            exemptions = exemptions + filers * p_baseline.amount

            # Preserve the baseline AGI phase-out exactly: scale the total by the
            # same stepped fraction above the filing-status AGI threshold.
            agi = tax_unit("adjusted_gross_income", period)
            filing_status = tax_unit("filing_status", period)
            excess_agi = max_(0, agi - p_baseline.agi_threshold[filing_status])
            steps = ceil(excess_agi / p_baseline.agi_step_size[filing_status])
            offset_fraction = p_baseline.agi_step_fraction * steps
            offset = offset_fraction * exemptions
            return max_(0, exemptions - offset)

    class reform(Reform):
        def apply(self):
            self.update_variable(mn_exemptions)

    return reform


def create_mn_dependent_exemption_reform_fn(parameters, period, bypass: bool = False):
    if bypass:
        return create_mn_dependent_exemption()

    p = parameters.gov.contrib.states.mn.dependent_exemption

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_mn_dependent_exemption()
    else:
        return None


mn_dependent_exemption_reform = create_mn_dependent_exemption_reform_fn(
    None, None, bypass=True
)
