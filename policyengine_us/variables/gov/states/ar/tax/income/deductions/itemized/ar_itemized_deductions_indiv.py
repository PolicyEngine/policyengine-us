from policyengine_us.model_api import *


class ar_itemized_deductions_indiv(Variable):
    value_type = float
    entity = Person
    label = "Arkansas itemized deductions when married couples are filing separately"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR3_ItemizedDeduction.pdf",
        # 2025 Form AR3, lines 30-35
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR3_ItemizedDeduction.pdf#page=1",
        # PDF pages 12, 22
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2021_AR1000F_and_AR1000NR_Instructions.pdf#page=20",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        # Arkansas does not tie itemization choice to federal choice.
        p = parameters(period).gov.states.ar.tax.income.deductions.itemized.sources
        unit_deds = add(person.tax_unit, period, p.individual)
        # Arkansas freezes IRC 163 as of January 1, 2017, when the premium
        # deduction had expired after 2016 (AR3 interest lines 8-10).
        disallowed_interest = parameters(
            period
        ).gov.states.ar.tax.income.deductions.itemized.disallowed_interest_components
        if disallowed_interest:
            unit_deds = unit_deds - add(person.tax_unit, period, disallowed_interest)
        person_agi = person("ar_agi_indiv", period)
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        # Work in whole cents, so that storing AGI as a 32-bit number doesn't move
        # an exact half percent. Above $131,072, 32-bit storage can't hold every
        # cent, so there a tie that includes cents can still fall either way.
        head_cents = np.round(
            person.tax_unit.sum(where(is_head, person_agi, 0)).astype(float) * 100
        )
        spouse_cents = np.round(
            person.tax_unit.sum(where(is_spouse, person_agi, 0)).astype(float) * 100
        )
        total_cents = head_cents + spouse_cents

        # AR3 rounds the primary filer's AGI share to the nearest whole percent.
        # DFA does not specify percentage ties. We use half-up, consistent
        # with its dollar-rounding example (instructions p. 12).
        has_agi = total_cents > 0
        head_share = np.zeros_like(total_cents)
        head_percent = 100 * head_cents[has_agi] / total_cents[has_agi]
        head_share[has_agi] = np.floor(head_percent + 0.5) / 100
        head_deds = unit_deds * head_share
        return where(
            is_head, head_deds, where(is_spouse & has_agi, unit_deds - head_deds, 0)
        )
