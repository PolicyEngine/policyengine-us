from policyengine_us.model_api import *
from policyengine_core.periods import period as period_


def create_ks_dependent_exemption() -> Reform:
    class ks_eligible_dependents_count(Variable):
        value_type = int
        entity = TaxUnit
        label = "Kansas eligible dependents count"
        definition_period = YEAR
        defined_for = StateCode.KS

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.ks.dependent_exemption

            person = tax_unit.members
            age = person("age", period)
            # A return on which the filer (or, if joint, either spouse) can be
            # claimed as a dependent has no dependents (IRC 152(b)(1)), unless
            # the would-be claimant meets the filing exception (Publication 501).
            no_dependents = tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
            )
            is_dependent = person("is_tax_unit_dependent", period)

            # Apply age limit if in effect.
            if p.age_limit.in_effect:
                age_threshold = p.age_limit.threshold
                eligible_dependents = is_dependent & (age < age_threshold)
            else:
                eligible_dependents = is_dependent

            return where(no_dependents, 0, tax_unit.sum(eligible_dependents))

    class ks_dependent_exemption(Variable):
        value_type = float
        entity = TaxUnit
        label = "Kansas dependent exemption"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.KS

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.ks.dependent_exemption

            dependents_count = tax_unit("ks_eligible_dependents_count", period)
            return dependents_count * p.amount

    class ks_dependent_exemptions(Variable):
        value_type = float
        entity = TaxUnit
        label = "Kansas dependent exemptions"
        unit = USD
        definition_period = YEAR
        reference = "https://law.justia.com/codes/kansas/chapter-79/article-32/section-79-32-121/"
        defined_for = StateCode.KS

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.states.ks.tax.income.exemptions
            # Separated, age-gated and re-priced dependent exemption. The
            # other parts of ks_exemptions (personal, disabled veteran,
            # newborn and stillbirth) keep their baseline formulas.
            repriced_amount = tax_unit("ks_dependent_exemption", period)
            if p.by_filing_status.in_effect:
                # In this regime Kansas provides no per-person exemption for a
                # dependent beyond the dependent amount, so over-age dependents
                # fall back to nothing.
                return repriced_amount
            # Consolidated regime: each person, dependents included, receives
            # the consolidated per-person exemption, so over-age dependents
            # fall back to that amount.
            no_dependents = tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
            )
            dependents = where(
                no_dependents, 0, tax_unit("tax_unit_dependents", period)
            )
            eligible_dependents = tax_unit("ks_eligible_dependents_count", period)
            over_age_dependents = dependents - eligible_dependents
            return repriced_amount + over_age_dependents * p.consolidated.amount

    class reform(Reform):
        def apply(self):
            self.update_variable(ks_eligible_dependents_count)
            self.update_variable(ks_dependent_exemption)
            self.update_variable(ks_dependent_exemptions)

    return reform


def create_ks_dependent_exemption_reform_fn(parameters, period, bypass: bool = False):
    if bypass:
        return create_ks_dependent_exemption()

    p = parameters.gov.contrib.states.ks.dependent_exemption

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ks_dependent_exemption()
    else:
        return None


ks_dependent_exemption_reform = create_ks_dependent_exemption_reform_fn(
    None, None, bypass=True
)
