from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction import (
    qualified_tips as federal_qualified_tips,
)


class in_county_tax_adjacent_state_income_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana county tax exclusion for income taxed locally in an adjacent out-of-state county"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.6-2-2",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.6-8-7",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-31",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-32",
        "https://forms.in.gov/Download.aspx?id=17279#page=1",  # Schedule CT-40, lines 5-6
        "https://forms.in.gov/Download.aspx?id=17336#page=53",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income
        county = tax_unit.household("county_str", period)
        eligible_county = np.isin(
            county, p.county_tax.adjacent_state_income_exclusion_counties
        )
        income = tax_unit("in_adjacent_state_locally_taxed_income", period)
        # IC 6-3-2-31(c) and 6-3-2-32(c): for IC 6-3.6 purposes, the tips and
        # overtime deductions are prorated by the share of qualified tips or
        # overtime still included in adjusted gross income after this
        # exclusion. The excluded share of each deduction therefore reduces the
        # exclusion. Applies only in years where the deductions reduce Indiana
        # AGI.
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        deductions = p.deductions.deductions
        excluded_tip_deduction = 0
        excluded_overtime_deduction = 0
        if "in_tip_income_deduction" in deductions:
            qualified_tips = tax_unit.sum(
                federal_qualified_tips(person, period, parameters) * head_or_spouse
            )
            excluded_tips = tax_unit(
                "in_adjacent_state_locally_taxed_qualified_tips", period
            )
            tip_share = min_(
                1,
                np.divide(
                    excluded_tips,
                    qualified_tips,
                    out=np.zeros_like(qualified_tips),
                    where=qualified_tips > 0,
                ),
            )
            excluded_tip_deduction = (
                tax_unit("in_tip_income_deduction", period) * tip_share
            )
        if "in_overtime_income_deduction" in deductions:
            qualified_overtime = tax_unit.sum(
                person("fsla_overtime_premium", period) * head_or_spouse
            )
            excluded_overtime = tax_unit(
                "in_adjacent_state_locally_taxed_qualified_overtime", period
            )
            overtime_share = min_(
                1,
                np.divide(
                    excluded_overtime,
                    qualified_overtime,
                    out=np.zeros_like(qualified_overtime),
                    where=qualified_overtime > 0,
                ),
            )
            excluded_overtime_deduction = (
                tax_unit("in_overtime_income_deduction", period) * overtime_share
            )
        exclusion = max_(
            0, income - excluded_tip_deduction - excluded_overtime_deduction
        )
        return where(eligible_county, exclusion, 0)
