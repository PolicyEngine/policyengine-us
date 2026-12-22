from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.low_income.ar_low_income_tax_joint import (
    _ar_round_whole_dollar,
)

_ADDITIONAL_CREDIT_OVERRIDE_VARS = (
    "ar_additional_tax_credit_for_qualified_individuals",
    "ar_additional_tax_credit_for_qualified_individuals_potential",
    "ar_additional_tax_credit_for_qualified_individuals_person",
    "ar_non_refundable_credits",
)

_INFLATION_CREDIT_OVERRIDE_VARS = (
    "ar_inflation_relief_credit_person",
    "ar_inflation_relief_credit",
    "ar_non_refundable_credits",
)


class ar_files_separately(Variable):
    value_type = bool
    entity = TaxUnit
    label = "married couple files separately on the Arkansas tax return"
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        # Filing Status 4: "IF ONE SPOUSE HAD A TOTAL NEGATIVE INCOME, YOU
        # MUST FILE MARRIED FILING JOINTLY."
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        indiv_tax_person = person = None
        person = tax_unit.members
        indiv_tax_person = person(
            "ar_income_tax_before_non_refundable_credits_indiv", period
        )
        itax_indiv = tax_unit.sum(indiv_tax_person)
        itax_joint = add(
            tax_unit,
            period,
            ["ar_income_tax_before_non_refundable_credits_joint"],
        )
        # Filing-status-sensitive credits (the Additional Tax Credit for
        # Qualified Individuals and the 2022-2023 Inflationary Relief Income
        # Tax Credit) use different income bases and/or schedules for joint vs
        # separate filing, which can change which path is cheaper. We compute
        # each credit for both paths independently to avoid circularity
        # (ar_files_separately -> credit -> ar_files_separately).
        # KEEP IN SYNC with
        # ar_additional_tax_credit_for_qualified_individuals_person.py and
        # ar_inflation_relief_credit_person.py.
        sim = tax_unit.simulation
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        has_spouse = tax_unit.any(person("is_tax_unit_spouse", period))
        joint = (filing_status == statuses.JOINT) | (
            (filing_status == statuses.SEPARATE) & has_spouse
        )
        joint_status = statuses.encode(
            where(joint, statuses.JOINT, filing_status.decode())
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        net_income = person("ar_net_taxable_income_joint", period)
        joint_income = tax_unit.sum(net_income)
        indiv_income = person("ar_taxable_income_indiv", period)

        # 1. Additional Tax Credit for Qualified Individuals.
        p = parameters(
            period
        ).gov.states.ar.tax.income.credits.additional_tax_credit_for_qualified_individuals
        try:
            max_add_credit = float(p.max_amount)
        except Exception:
            max_add_credit = 0.0
        add_credit_overridden = any(
            has_input_for_period(sim, v, period)
            for v in _ADDITIONAL_CREDIT_OVERRIDE_VARS
        )
        if max_add_credit > 0 and not add_credit_overridden:
            multiplier = where(joint, p.joint_multiplier, 1)
            max_joint = p.max_amount * multiplier
            increment = max_(p.reduction.increment, 1)
            excess_joint = max_(
                _ar_round_whole_dollar(joint_income) - p.reduction.start, 0
            )
            increments_joint = np.ceil(excess_joint / increment)
            reduction_joint = increments_joint * p.reduction.amount * multiplier
            divisor_joint = where(joint, 2, 1)
            joint_credit_person = max_(max_joint - reduction_joint, 0) / divisor_joint
            credit_joint = tax_unit.sum(
                tax_unit.project(joint_credit_person) * head_or_spouse
            )

            excess_sep = max_(
                _ar_round_whole_dollar(indiv_income) - p.reduction.start, 0
            )
            increments_sep = np.ceil(excess_sep / increment)
            reduction_sep = increments_sep * p.reduction.amount
            sep_credit_person = max_(p.max_amount - reduction_sep, 0)
            credit_sep = tax_unit.sum(sep_credit_person * head_or_spouse)
        else:
            credit_joint = 0
            credit_sep = 0

        # 2. 2022-2023 Inflationary Relief Income Tax Credit (Act 6 of 2023S1
        # §4: requires >= $1 net taxable income and is bounded by individual
        # tax liability per spouse when filing separately/combined).
        p_infl = parameters(period).gov.states.ar.tax.income.credits.inflationary_relief
        try:
            max_infl_joint_scalar = float(p_infl.max_amount.JOINT)
            max_infl_sep_scalar = float(p_infl.max_amount.SEPARATE)
        except Exception:
            max_infl_joint_scalar = 0.0
            max_infl_sep_scalar = 0.0
        infl_overridden = any(
            has_input_for_period(sim, v, period)
            for v in _INFLATION_CREDIT_OVERRIDE_VARS
        )
        if max(max_infl_joint_scalar, max_infl_sep_scalar) > 0 and not infl_overridden:
            # Joint path: effective Arkansas joint status on joint_income (>= $1).
            max_j = p_infl.max_amount[joint_status]
            start_j = p_infl.reduction.start[joint_status]
            inc_j = max_(p_infl.reduction.increment[joint_status], 1)
            amt_j = p_infl.reduction.amount[joint_status]
            red_j = np.ceil(max_(joint_income - start_j, 0) / inc_j) * amt_j
            divisor_j = where(joint, 2, 1)
            infl_joint_person = (
                where(joint_income >= 1, max_(max_j - red_j, 0), 0) / divisor_j
            )
            infl_joint = min_(
                tax_unit.sum(tax_unit.project(infl_joint_person) * head_or_spouse),
                itax_joint,
            )

            # Separate path: SEPARATE schedule per spouse on indiv_income (>= $1),
            # capped at each spouse's individual tax liability.
            max_s = p_infl.max_amount.SEPARATE
            start_s = p_infl.reduction.start.SEPARATE
            inc_s = max_(p_infl.reduction.increment.SEPARATE, 1)
            amt_s = p_infl.reduction.amount.SEPARATE
            red_s = np.ceil(max_(indiv_income - start_s, 0) / inc_s) * amt_s
            infl_sep_person = where(indiv_income >= 1, max_(max_s - red_s, 0), 0)
            infl_sep = tax_unit.sum(
                min_(infl_sep_person, indiv_tax_person) * head_or_spouse
            )
        else:
            infl_joint = 0
            infl_sep = 0

        # Only a married couple can file separately on the same Arkansas
        # return; single, head-of-household, and surviving-spouse filers
        # always take the combined (joint) path. Without this gate an
        # unmarried filer could be routed to the separate path and pick up
        # the separate-path additional tax credit for qualified individuals,
        # which reads regular individual taxable income rather than the
        # low-income-table net taxable income.
        married = (filing_status == statuses.JOINT) | (
            filing_status == statuses.SEPARATE
        )
        # A couple must file jointly if either spouse had a total negative
        # income. Total income (line 23) is each spouse's column of gross
        # income (including any waived active-duty military pay) less the
        # exemptions subtracted within it, before any floor.
        claims_military_exemption = person(
            "ar_claims_military_service_income_exemption", period
        )
        waived_military_pay = where(
            claims_military_exemption,
            0,
            max_(person("military_service_income", period), 0),
        )
        total_income = (
            person("ar_gross_income_indiv", period)
            + waived_military_pay
            - person("ar_exemptions", period)
            + person("ar_other_subtractions", period)
        )
        negative_total_income = tax_unit.any(head_or_spouse & (total_income < 0))
        # When joint gross, AGI, or taxable income is supplied directly
        # without individual-column inputs and exceeds the amount implied by
        # underlying income inputs, do not route to separate filing with empty
        # individual columns.
        incomplete_indiv_inputs = np.zeros(tax_unit.count, dtype=bool)
        has_indiv_column_input = any(
            has_input_for_period(sim, v, period)
            for v in (
                "ar_gross_income_indiv",
                "ar_agi_indiv",
                "ar_taxable_income_indiv",
                "ar_income_tax_before_non_refundable_credits_indiv",
            )
        )
        if not has_indiv_column_input:
            gross_joint_supplied = has_input_for_period(
                sim, "ar_gross_income_joint", period
            )
            agi_joint_supplied = has_input_for_period(sim, "ar_agi_joint", period)
            ti_joint_supplied = has_input_for_period(
                sim, "ar_taxable_income_joint", period
            )
            net_ti_joint_supplied = has_input_for_period(
                sim, "ar_net_taxable_income_joint", period
            )
            cap_gain_diff = person("ar_taxable_capital_gains_joint", period) - person(
                "ar_taxable_capital_gains_indiv", period
            )
            if gross_joint_supplied:
                supplied_gross_j = tax_unit.sum(
                    where(head_or_spouse, person("ar_gross_income_joint", period), 0)
                )
                expected_gross_j = tax_unit.sum(
                    where(
                        head_or_spouse,
                        person("ar_gross_income_indiv", period) + cap_gain_diff,
                        0,
                    )
                )
                incomplete_indiv_inputs = incomplete_indiv_inputs | (
                    supplied_gross_j > expected_gross_j + 1.0
                )
            if agi_joint_supplied:
                gross_ref = (
                    person("ar_gross_income_indiv", period) + cap_gain_diff
                    if gross_joint_supplied
                    else person("ar_gross_income_joint", period)
                )
                computed_joint_agi = tax_unit.sum(
                    where(
                        head_or_spouse,
                        gross_ref
                        + waived_military_pay
                        - person("ar_exemptions", period),
                        0,
                    )
                )
                supplied_joint_agi = tax_unit.sum(
                    where(head_or_spouse, person("ar_agi_joint", period), 0)
                )
                incomplete_indiv_inputs = incomplete_indiv_inputs | (
                    supplied_joint_agi > computed_joint_agi + 1.0
                )
            if ti_joint_supplied:
                gross_ref_ti = (
                    person("ar_gross_income_indiv", period) + cap_gain_diff
                    if gross_joint_supplied
                    else person("ar_gross_income_joint", period)
                )
                computed_agi_for_ti = tax_unit.sum(
                    where(
                        head_or_spouse,
                        gross_ref_ti
                        + waived_military_pay
                        - person("ar_exemptions", period),
                        0,
                    )
                )
                computed_ti_j = max_(
                    computed_agi_for_ti
                    - tax_unit.sum(person("ar_deduction_joint", period)),
                    0,
                )
                supplied_ti_j = tax_unit.sum(
                    where(head_or_spouse, person("ar_taxable_income_joint", period), 0)
                )
                incomplete_indiv_inputs = incomplete_indiv_inputs | (
                    supplied_ti_j > computed_ti_j + 1.0
                )
            if net_ti_joint_supplied and not agi_joint_supplied:
                gross_ref_net = (
                    person("ar_gross_income_indiv", period) + cap_gain_diff
                    if gross_joint_supplied
                    else person("ar_gross_income_joint", period)
                )
                computed_agi_for_net = max_(
                    tax_unit.sum(
                        where(
                            head_or_spouse,
                            gross_ref_net
                            + waived_military_pay
                            - person("ar_exemptions", period),
                            0,
                        )
                    ),
                    0,
                )
                supplied_net_ti_j = tax_unit.sum(where(head_or_spouse, net_income, 0))
                incomplete_indiv_inputs = incomplete_indiv_inputs | (
                    supplied_net_ti_j > computed_agi_for_net + 1.0
                )
        # Compare after filing-method-sensitive credits.
        separate_cheaper = max_(itax_indiv - credit_sep - infl_sep, 0) < max_(
            itax_joint - credit_joint - infl_joint, 0
        )
        return (
            married
            & ~negative_total_income
            & ~incomplete_indiv_inputs
            & separate_cheaper
        )
