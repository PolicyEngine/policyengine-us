from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import SOCIAL_SECURITY_COMPONENTS


class medicaid_magi_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level Medicaid MAGI"
    unit = USD
    documentation = (
        "Each person's MAGI-based income: their Medicaid AGI plus the MAGI "
        "additions. A person-level addition, such as tax-exempt interest, is "
        "the person's own; an addition recorded only for the tax unit is "
        "divided equally between the head and spouse. Social Security "
        "benefits stay with the person who receives them (with any unallocated "
        "tax-unit residual split equally among filers), so changes in federal "
        "Social Security taxability do not shift Medicaid MAGI between spouses. "
        "Dependents' known benefits are not allocated to filers; the dependent "
        "filing rule in medicaid_household_income determines whether they count. "
        "When a dependent's supplied person total is zero but a benefit "
        "component is explicitly reported, use those reported components "
        "for Medicaid MAGI. "
        "The Alaska dividend paid with taxable energy relief follows the "
        "receipt-month rule in medicaid_adjusted_gross_income_person. "
        "This amount is not floored at zero, so one household member's loss "
        "offsets the others' income in medicaid_household_income, which "
        "floors the household's total."
    )
    definition_period = YEAR
    reference = (
        # 42 USC 1396a(e)(14)(G)
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXIX-sec1396a.pdf#page=26",
        # 26 USC 36B(d)(2)(B); PDF pages 4-5
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/pdf/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec36B.pdf#page=4",
        # 42 CFR 435.603(d)(2)(i), (e); PDF pages 1-2
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=1",
    )

    def formula(person, period, parameters):
        agi = person("medicaid_adjusted_gross_income_person", period)
        gov = parameters(period).gov
        additions = gov.hhs.medicaid.income.modification
        sources = gov.irs.gross_income.sources
        total = agi
        for addition in additions:
            variable = person.entity.get_variable(addition, check_existence=True)
            if variable.entity.is_person:
                total = total + person(addition, period)
            else:
                amount = person.tax_unit(addition, period)
                share = filer_share(person, period, 0 * amount)
                if (
                    addition == "tax_exempt_social_security"
                    and "taxable_social_security" in sources
                ):
                    # Remove the taxable amount already in AGI. The tax-unit
                    # exempt amount includes dependent benefits, while its
                    # taxable amount is allocated only to filers. Keep each
                    # dependent's known benefits with that dependent, before
                    # sharing the unallocated residual between filers.
                    taxable = max_(0, person("taxable_social_security", period))
                    total = total - taxable
                    reported_ss = max_(0, person("social_security", period))
                    dependent_ss = where(share == 0, reported_ss, 0)
                    dependent_in_total = dependent_ss
                    missing_dependent = (share == 0) & (reported_ss == 0)
                    simulation = person.simulation
                    if np.any(missing_dependent) and has_input_for_period(
                        simulation, "social_security", period
                    ):
                        # Supplying the person total for one member can mask
                        # component inputs for another (the unsupplied total
                        # defaults to zero). Recover explicitly reported
                        # dependent components, without adding them again to
                        # a nonzero person total or estimating benefits.
                        component_ss = 0 * reported_ss
                        for component in SOCIAL_SECURITY_COMPONENTS:
                            # Initial public inputs are routed through the
                            # component's reported source by SSA compatibility.
                            # A later explicit public override takes precedence.
                            recorded = simulation._get_recorded_input_array(
                                component, period
                            )
                            if recorded is None:
                                recorded = simulation._get_recorded_input_array(
                                    f"{component}_reported", period
                                )
                            if recorded is not None:
                                known_missing = missing_dependent & (recorded != 0)
                                if np.any(known_missing):
                                    component_ss += where(
                                        known_missing, person(component, period), 0
                                    )
                        dependent_ss = where(
                            missing_dependent, max_(0, component_ss), dependent_ss
                        )
                        # A supplied tax-unit aggregate includes the child's
                        # known amount. A calculated aggregate instead sums
                        # the person totals, in which the recovered component
                        # was missing, so don't subtract it from the filers.
                        if has_input_for_period(
                            simulation, "tax_unit_social_security", period
                        ) or has_input_for_period(simulation, addition, period):
                            dependent_in_total = dependent_ss
                    total_ss = max_(
                        0,
                        amount
                        + person.tax_unit.sum(where(share > 0, taxable, 0))
                        - person.tax_unit.sum(dependent_in_total),
                    )
                    own_ss = where(share > 0, reported_ss, 0)
                    filers_own_ss = person.tax_unit.sum(own_ss)
                    allocated = where(
                        filers_own_ss > 0,
                        where(
                            total_ss < filers_own_ss,
                            own_ss
                            * (total_ss / where(filers_own_ss > 0, filers_own_ss, 1)),
                            own_ss + max_(0, total_ss - filers_own_ss) * share,
                        ),
                        total_ss * share,
                    )
                    total = total + allocated + dependent_ss
                else:
                    total = total + amount * share
        return total
