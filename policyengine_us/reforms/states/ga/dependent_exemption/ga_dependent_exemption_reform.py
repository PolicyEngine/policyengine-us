from policyengine_us.model_api import *
from policyengine_core.periods import period as period_


def create_ga_dependent_exemption() -> Reform:
    class ga_eligible_dependents_count(Variable):
        value_type = int
        entity = TaxUnit
        label = "Georgia eligible dependents count"
        definition_period = YEAR
        defined_for = StateCode.GA

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.ga.dependent_exemption

            person = tax_unit.members
            age = person("age", period)
            # A return on which the filer (or, if joint, either spouse) can be
            # claimed as a dependent has no dependents (IRC 152(b)(1)), as in
            # the baseline formula.
            filer_is_dependent = person.tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
            )
            is_dependent = person("is_tax_unit_dependent", period) & ~filer_is_dependent

            # Apply age limit if in effect.
            if p.age_limit.in_effect:
                age_threshold = p.age_limit.threshold
                eligible_dependents = is_dependent & (age < age_threshold)
            else:
                eligible_dependents = is_dependent

            count = tax_unit.sum(eligible_dependents)

            # Unborn children count as dependents, as in the baseline
            # ga_exemptions (O.C.G.A. § 48-7-26(a), HB 481 (2019) Section
            # 12). They are under any age threshold, so they count whether
            # or not the age limit is on.
            p_ga = parameters(period).gov.states.ga.tax.income.exemptions
            if p_ga.unborn_child.in_effect:
                unborn = tax_unit_non_dep_add(tax_unit, period, ["current_pregnancies"])
                return_is_claimable = tax_unit(
                    "head_or_spouse_is_dependent_elsewhere_without_filing_exception",
                    period,
                )
                count = count + where(return_is_claimable, 0, unborn)
            return count

    class ga_dependent_exemption(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia dependent exemption"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.ga.dependent_exemption

            dependents_count = tax_unit("ga_eligible_dependents_count", period)
            return dependents_count * p.amount

    class ga_exemptions(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia Exemptions"
        defined_for = StateCode.GA
        unit = USD
        definition_period = YEAR
        reference = (
            "https://apps.dor.ga.gov/FillableForms/PDFViewer/Index?form=2022GA500",
        )

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.states.ga.tax.income.exemptions

            # Separated, age-gated and re-priced dependent exemption. Georgia
            # provides no per-dependent personal exemption, so over-age dependents
            # fall back to the personal treatment, which is nothing.
            dependent_exemptions = tax_unit("ga_dependent_exemption", period)

            if p.personal.availability:
                filing_status = tax_unit("filing_status", period)
                personal_exemptions = p.personal.amount[filing_status]
                return personal_exemptions + dependent_exemptions
            return dependent_exemptions

    class reform(Reform):
        def apply(self):
            self.update_variable(ga_eligible_dependents_count)
            self.update_variable(ga_dependent_exemption)
            self.update_variable(ga_exemptions)

    return reform


def create_ga_dependent_exemption_reform_fn(parameters, period, bypass: bool = False):
    if bypass:
        return create_ga_dependent_exemption()

    p = parameters.gov.contrib.states.ga.dependent_exemption

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ga_dependent_exemption()
    else:
        return None


ga_dependent_exemption_reform = create_ga_dependent_exemption_reform_fn(
    None, None, bypass=True
)
