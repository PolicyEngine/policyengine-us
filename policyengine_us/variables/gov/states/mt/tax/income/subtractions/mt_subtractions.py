from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable

_INTEREST_EXEMPTION_GUARD_VARS = (
    "mt_interest_exemption_person",
    "mt_interest_exemption",
    "mt_interest_exemption_eligible_person",
)

_DISABILITY_EXCLUSION_GUARD_VARS = (
    "mt_disability_income_exclusion_person",
    "mt_agi_before_disability_income_exclusion",
)


def _mt_disability_exclusion_indiv(
    person, period, parameters, use_separate_interest=True
):
    """Montana disability income exclusion using separate-column subtractions."""
    p_sub = parameters(period).gov.states.mt.tax.income.subtractions
    p_dis = p_sub.disability_income
    tax_unit = person.tax_unit
    on_return = person("is_tax_unit_head_or_spouse", period)

    # Compute combined AGI before disability exclusion using separate-column
    # senior interest and pension exemptions (2022 Form 2 instructions, Line 32 worksheet).
    agi = tax_unit.sum(person("adjusted_gross_income_person", period))
    additions = tax_unit.sum(person("mt_additions", period) * on_return)
    other_sources = [
        (
            "mt_interest_exemption_indiv"
            if use_separate_interest and source == "mt_interest_exemption_person"
            else source
        )
        for source in p_sub.subtractions
        if source != "mt_disability_income_exclusion_person"
    ]
    other_subtractions = max_(add(person, period, other_sources), 0)
    combined_subtractions = tax_unit.sum(
        (other_subtractions + person("mt_pension_exemption_indiv", period)) * on_return
    )
    agi_before_disability = agi + additions - combined_subtractions

    eligible = person("mt_disability_income_exclusion_eligible_person", period)
    benefits = person("taxable_disability_benefits", period)
    capped_benefits = eligible * min_(p_dis.cap, benefits)
    total_capped_benefits = tax_unit.sum(capped_benefits)
    excess_agi = max_(agi_before_disability - p_dis.reduction_threshold, 0)
    total_exclusion = max_(total_capped_benefits - excess_agi, 0)
    share = np.divide(
        capped_benefits,
        total_capped_benefits,
        out=np.zeros_like(capped_benefits),
        where=total_capped_benefits > 0,
    )
    return p_dis.in_effect * total_exclusion * share


def mt_subtractions_for_separate_return(person, period, parameters):
    """Montana subtractions for separate filing with per-spouse senior interest exemptions.

    Substitutes ``mt_interest_exemption_indiv`` before the zero floor and
    updates the separate-column disability exclusion phaseout per the 2022
    Form 2 Line 32 worksheet, guarding each independently on direct inputs
    and variable reforms/abolitions.
    """
    sim = person.simulation
    system = sim.tax_benefit_system
    # Always read mt_subtractions unconditionally for branch invalidation.
    base_subtractions = person("mt_subtractions", period)
    if has_input_for_period(sim, "mt_subtractions", period) or reform_changed_variable(
        system, "mt_subtractions", period
    ):
        return base_subtractions

    p = parameters(period).gov.states.mt.tax.income.subtractions
    use_separate_interest = (
        "mt_interest_exemption_person" in p.subtractions
        and not any(
            has_input_for_period(sim, var, period)
            or reform_changed_variable(system, var, period)
            for var in _INTEREST_EXEMPTION_GUARD_VARS
        )
    )
    use_separate_disability = (
        "mt_disability_income_exclusion_person" in p.subtractions
        and not any(
            has_input_for_period(sim, var, period)
            or reform_changed_variable(system, var, period)
            for var in _DISABILITY_EXCLUSION_GUARD_VARS
        )
    )
    if not use_separate_interest and not use_separate_disability:
        return base_subtractions

    sources = [
        (
            "mt_interest_exemption_indiv"
            if use_separate_interest and s == "mt_interest_exemption_person"
            else s
        )
        for s in p.subtractions
        if not (
            use_separate_disability and s == "mt_disability_income_exclusion_person"
        )
    ]
    total_subtractions = add(person, period, sources)
    if use_separate_disability:
        total_subtractions = total_subtractions + _mt_disability_exclusion_indiv(
            person,
            period,
            parameters,
            use_separate_interest=use_separate_interest,
        )
    return max_(0, total_subtractions)


class mt_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Montana income subtractions"
    documentation = (
        "Subtractions from federal adjusted gross income through 2023 and from "
        "federal taxable income from 2024."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=5",
        # MCA 15-30-2120(3) governs the subtractions from 2024.
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions
        total_subtractions = add(person, period, p.subtractions)
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
