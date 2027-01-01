"""Optional SECA treatment of owners' signed pass-through residual profits.

The parallel draw base leaves the existing SE base available for cap ordering
and adds liability to the ordinary SECA tax leaves exactly once. See
docs/contributed_reforms/owners_draw.md for the input and classification contract.
"""

from policyengine_us.model_api import *
from policyengine_us.tools.social_security.owners_draw import (
    OwnersDrawParameters,
    compute_owners_draw,
)
from policyengine_us.variables.gov.irs.tax.self_employment.self_employment_social_security_tax import (
    self_employment_social_security_tax as baseline_oasdi_tax,
)
from policyengine_us.variables.gov.irs.tax.self_employment.self_employment_medicare_tax import (
    self_employment_medicare_tax as baseline_hi_tax,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employment_tax_ald_person import (
    self_employment_tax_ald_person as baseline_se_deduction,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    self_employed_health_insurance_earned_income_limit as baseline_sehi_limit,
    form_7206_line_13,
)
from policyengine_us.variables.household.expense.retirement.self_employed_pension_earned_income import (
    self_employed_pension_earned_income as baseline_pension_earned_income,
    pension_plan_earned_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
    passive_qualified_business_income as baseline_passive_qbi,
    qualified_business_income as baseline_qbi,
    net_qbi,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.sstb_qualified_business_income import (
    sstb_qualified_business_income as baseline_sstb_qbi,
)
from policyengine_us.variables.gov.ssa.social_security.ss_aime import (
    ss_aime as baseline_aime,
    _compute_aime,
)


def _enabled(period, parameters):
    p = parameters(period).gov.contrib.ssa.owners_draw
    return p.in_effect and period.start.year >= p.start_year


_DRAW_INPUT_VARIABLES = {
    "s_corp_income": "s_corp_income",
    "partnership_income": "partnership_income",
    "passive_income": "passive_partnership_s_corp_income",
    "already_se_income": "partnership_self_employment_net_earnings",
    "subsets_are_disjoint": "owners_draw_subsets_are_disjoint",
    "passive_se_overlap": "owners_draw_passive_se_overlap",
    "covered_wages": "taxable_earnings_for_social_security",
    "existing_covered_se": "social_security_taxable_self_employment_income",
}


def _draw(person, period, parameters, output):
    """Delegate one stage while honoring directly supplied intermediate inputs."""
    return compute_owners_draw(
        period.start.year,
        inputs=lambda name: person(_DRAW_INPUT_VARIABLES[name], period),
        parameters=OwnersDrawParameters.from_policy_parameters(
            parameters(period).gov,
            current_law_gov=parameters.current_law(period).gov,
            year=period.start.year,
            output=output,
        ),
        output=output,
        overrides=lambda name: person(f"owners_draw_{name}", period),
    )


def _qbi(person, period, parameters, **part):
    """Net QBI, with the draw's tax taken from the profits that bore it."""
    draw_profits = 0
    if _enabled(period, parameters):
        # Only a deductible draw tax is in self_employment_tax_ald_person.
        draw_profits = where(
            parameters(period).gov.contrib.ssa.owners_draw.half_seca_deduction,
            person("owners_draw_niit_exclusion", period),
            0,
        )
    return net_qbi(person, period, parameters, draw_profits=draw_profits, **part)


def create_owners_draw():
    class owners_draw_subsets_are_disjoint(Variable):
        value_type = bool
        entity = Person
        definition_period = YEAR
        label = "Assert passive and already-SE pass-through subsets are disjoint"
        documentation = (
            "Caller-validated assertion for the supplied signed entity totals. "
            "Otherwise supply owners_draw_passive_se_overlap when both subsets "
            "are nonzero."
        )

    class owners_draw_passive_se_overlap(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        default_value = np.nan
        label = "Signed overlap of passive and already-SE partnership income"
        documentation = (
            "Intersection already included in both passive pass-through income "
            "and partnership SE net earnings, not an additional income source."
        )

    class owners_draw_active_income(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Signed pass-through residual eligible for owners' draw"
        reference = "https://www.ssa.gov/OACT/solvency/provisions/coverage.html"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "active_income")

    class owners_draw_planned_gross(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Planned gross owners' draw before the separate reporting floor"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "planned_gross")

    class owners_draw_net_earnings_factor(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Net earnings factor applied to owners' draw"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "net_earnings_factor")

    class owners_draw_gross(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Actual gross owners' draw accepted by the reporting floor"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "gross")

    class owners_draw_net_earnings(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Adjusted owners' draw before the OASDI room cap"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "net_earnings")

    class owners_draw_oasdi_room(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "OASDI room after wages and existing adjusted SE earnings"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "oasdi_room")

    class owners_draw_oasdi_base(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Owners' draw subject to SECA OASDI"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "oasdi_base")

    class owners_draw_oasdi_tax(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Incremental SECA OASDI tax on owners' draw"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "oasdi_tax")

    class owners_draw_hi_tax(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Optional incremental SECA HI tax on owners' draw"

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "hi_tax")

    class owners_draw_niit_exclusion(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Gross owners' profits subject to SECA for active NIIT exclusion"
        documentation = (
            "Subtract from a broadened active NIIT residual: OASDI base divided "
            "by the netting factor, or the whole actual gross draw with HI on. "
            "Existing gross active partnership SE earnings are excluded separately."
        )

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "niit_exclusion")

    class owners_draw_credited_earnings(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD
        label = "Adjusted owners' draw available to an annual benefit ledger"
        documentation = (
            "Add to annual covered earnings before the ordinary benefit cap. "
            "This flag has no effect on tax liability or reported benefits."
        )

        def formula(person, period, parameters):
            return _draw(person, period, parameters, "credited_earnings")

    class self_employment_social_security_tax(baseline_oasdi_tax):
        def formula(person, period, parameters):
            return baseline_oasdi_tax.formula(person, period, parameters) + person(
                "owners_draw_oasdi_tax", period
            )

    class self_employment_medicare_tax(baseline_hi_tax):
        def formula(person, period, parameters):
            return baseline_hi_tax.formula(person, period, parameters) + person(
                "owners_draw_hi_tax", period
            )

    class self_employment_tax_ald_person(baseline_se_deduction):
        def formula(person, period, parameters):
            if not _enabled(period, parameters):
                return baseline_se_deduction.formula(person, period, parameters)
            if not above_the_line(parameters, period, ["self_employment_tax_ald"]):
                return 0
            p = parameters(period).gov
            deductible_tax = person("self_employment_tax", period)
            if not p.contrib.ssa.owners_draw.half_seca_deduction:
                deductible_tax = max_(
                    0,
                    deductible_tax
                    - add(
                        person, period, ["owners_draw_oasdi_tax", "owners_draw_hi_tax"]
                    ),
                )
            return deductible_tax * p.irs.ald.self_employment_tax.percent_deductible

    class self_employed_health_insurance_earned_income_limit(baseline_sehi_limit):
        def formula(person, period, parameters):
            if not _enabled(period, parameters):
                return baseline_sehi_limit.formula(person, period, parameters)
            # Form 7206 as in the baseline formula, except that line 5 also
            # counts the gross owners' profits that bear SECA under this
            # reform (owners_draw_niit_exclusion: the OASDI base divided by
            # the net-earnings factor, or the whole gross draw with HI on),
            # and only when half_seca_deduction puts that SECA into
            # self_employment_tax_ald_person, which line 7 apportions. Draw
            # profits above the OASDI room with HI off, or whose SECA is not
            # deductible, stay out of line 5, as on main.
            draw = parameters(period).gov.contrib.ssa.owners_draw
            draw_profits_in_line_7 = where(
                draw.half_seca_deduction,
                person("owners_draw_niit_exclusion", period),
                0,
            )
            # The draw profits enter line 5 only: the plan business is still
            # chosen among the baseline's Schedule C, farm, partnership and
            # S corporation businesses.
            return form_7206_line_13(
                person,
                period,
                parameters,
                other_line_5_profits=draw_profits_in_line_7,
            )

    class self_employed_pension_earned_income(baseline_pension_earned_income):
        def formula(person, period, parameters):
            if not _enabled(period, parameters):
                return baseline_pension_earned_income.formula(
                    person, period, parameters
                )
            # Pub. 560 step 2 takes the plan businesses' share of
            # Schedule 1 line 15, split by net profit as on Form 7206 lines 5
            # to 8. As in the health insurance limit above, the draw profits
            # whose SECA is in line 15 join the profits it is split over.
            draw_profits_in_line_15 = where(
                parameters(period).gov.contrib.ssa.owners_draw.half_seca_deduction,
                person("owners_draw_niit_exclusion", period),
                0,
            )
            return pension_plan_earned_income(
                person, period, other_line_5_profits=draw_profits_in_line_15
            )

    class qualified_business_income(baseline_qbi):
        # Core doesn't pass defined_for on to a replacement variable.
        defined_for = "business_is_qualified"

        def formula(person, period, parameters):
            return _qbi(person, period, parameters)

    class sstb_qualified_business_income(baseline_sstb_qbi):
        def formula(person, period, parameters):
            return _qbi(person, period, parameters, sstb=True)

    class passive_qualified_business_income(baseline_passive_qbi):
        defined_for = "business_is_qualified"

        def formula(person, period, parameters):
            return _qbi(person, period, parameters, passive_part=True)

    class ss_aime(baseline_aime):
        defined_for = "ss_aime_eligible"

        def formula(person, period, parameters):
            supplied = person("ss_aime_input", period)
            computed = _compute_aime(
                person,
                period,
                parameters,
                additional_earnings_variable="owners_draw_credited_earnings",
            )
            return where(supplied > 0, supplied, computed)

    class reform(Reform):
        def apply(self):
            for variable in (
                owners_draw_subsets_are_disjoint,
                owners_draw_passive_se_overlap,
                owners_draw_active_income,
                owners_draw_planned_gross,
                owners_draw_net_earnings_factor,
                owners_draw_gross,
                owners_draw_net_earnings,
                owners_draw_oasdi_room,
                owners_draw_oasdi_base,
                owners_draw_oasdi_tax,
                owners_draw_hi_tax,
                owners_draw_niit_exclusion,
                owners_draw_credited_earnings,
            ):
                self.update_variable(variable)
            self.update_variable(self_employment_social_security_tax)
            self.update_variable(self_employment_medicare_tax)
            self.update_variable(self_employment_tax_ald_person)
            self.update_variable(self_employed_health_insurance_earned_income_limit)
            self.update_variable(self_employed_pension_earned_income)
            self.update_variable(qualified_business_income)
            self.update_variable(sstb_qualified_business_income)
            self.update_variable(passive_qualified_business_income)
            self.update_variable(ss_aime)

    return reform


def create_owners_draw_reform(parameters, period, bypass=False):
    if bypass or any(
        value.value
        for value in parameters.gov.contrib.ssa.owners_draw.in_effect.values_list
    ):
        return create_owners_draw()
    return None


owners_draw = create_owners_draw_reform(None, None, bypass=True)
