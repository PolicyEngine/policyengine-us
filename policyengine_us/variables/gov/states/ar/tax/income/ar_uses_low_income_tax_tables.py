from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    ar_regular_income_tax,
)
from policyengine_us.variables.gov.states.ar.tax.income.low_income.ar_low_income_tax_joint import (
    _ar_round_whole_dollar,
)

_ADDITIONAL_CREDIT_OVERRIDE_VARS = (
    "ar_additional_tax_credit_for_qualified_individuals",
    "ar_additional_tax_credit_for_qualified_individuals_potential",
    "ar_additional_tax_credit_for_qualified_individuals_person",
    "ar_non_refundable_credits",
)


def _ar_joint_additional_credit(tax_unit, period, parameters, joint_income):
    """Additional tax credit for qualified individuals on the joint path."""
    p = parameters(
        period
    ).gov.states.ar.tax.income.credits.additional_tax_credit_for_qualified_individuals
    filing_status = tax_unit("filing_status", period)
    statuses = filing_status.possible_values
    has_spouse = tax_unit.any(tax_unit.members("is_tax_unit_spouse", period))
    joint = (filing_status == statuses.JOINT) | (
        (filing_status == statuses.SEPARATE) & has_spouse
    )
    multiplier = where(joint, p.joint_multiplier, 1)
    max_amount = p.max_amount * multiplier
    increment = max_(p.reduction.increment, 1)
    rounded_income = _ar_round_whole_dollar(joint_income)
    excess = max_(rounded_income - p.reduction.start, 0)
    increments = np.ceil(excess / increment)
    reduction = increments * p.reduction.amount * multiplier
    return max_(max_amount - reduction, 0)


class ar_uses_low_income_tax_tables(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Whether the filer uses the low income tax tables"
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=25",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ar.tax.income.rates.main
        person = tax_unit.members
        sim = tax_unit.simulation
        taxable_income = person("ar_taxable_income_joint", period)
        total_main_rate_person = max_(ar_regular_income_tax(taxable_income, p), 0)
        total_main_rate = tax_unit.sum(total_main_rate_person)
        low_income_tax = add(tax_unit, period, ["ar_low_income_tax_joint"])

        # Enforce A.C.A. § 26-51-301(h) Qualification 3 even when a caller
        # supplies an explicit finite ar_low_income_tax_joint override: a filer
        # claiming a retirement/disability exemption or active-duty military
        # pay exclusion cannot simultaneously use the Low Income Tax Tables.
        if has_input_for_period(sim, "ar_low_income_tax_joint", period):
            try:
                _ = parameters(
                    period
                ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits.employment_sources
                has_ret_params = True
            except Exception:
                has_ret_params = False
            if has_ret_params:
                p_ret = parameters(
                    period
                ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
                is_dep_ret = person("is_tax_unit_dependent", period)
                claims_retirement = tax_unit.any(
                    ~is_dep_ret
                    & (
                        (
                            person(
                                "ar_capped_retirement_or_disability_benefits_exemption_person",
                                period,
                            )
                            > 0
                        )
                        | person(
                            "ar_claims_retirement_or_disability_benefits_exemption_person",
                            period,
                        )
                        | (
                            p_ret.military_retirement_fully_exempt
                            & person(
                                "ar_claims_military_retirement_exemption_person",
                                period,
                            )
                        )
                    )
                )
            else:
                claims_retirement = np.zeros(tax_unit.count, dtype=bool)
            is_dependent = person("is_tax_unit_dependent", period)
            claims_military = tax_unit.any(
                ~is_dependent
                & (person("military_service_income", period) > 0)
                & person("ar_claims_military_service_income_exemption", period)
            )
            low_income_tax = where(
                claims_retirement | claims_military, np.inf, low_income_tax
            )

        # Skip the additional-credit comparison when the credit does not exist
        # for the period (e.g., before 2022) or when the caller supplied a
        # fixed credit amount (e.g., zero for a late return), so pre-2015
        # fixtures do not trigger ar_agi_joint and fixed credits do not skew
        # table selection.
        p_credit = parameters(
            period
        ).gov.states.ar.tax.income.credits.additional_tax_credit_for_qualified_individuals
        try:
            max_credit = float(p_credit.max_amount)
        except Exception:
            max_credit = 0.0
        credit_overridden = any(
            has_input_for_period(sim, v, period)
            for v in _ADDITIONAL_CREDIT_OVERRIDE_VARS
        )
        if max_credit <= 0 or credit_overridden:
            return np.isfinite(low_income_tax) & (total_main_rate > low_income_tax)

        # Compare after the Additional Tax Credit for Qualified Individuals,
        # which uses Line 28 net taxable income (regular taxable income on the
        # regular table vs AGI on the low-income table).
        reg_income = tax_unit.sum(taxable_income)
        low_income = max_(tax_unit.sum(person("ar_agi_joint", period)), 0)
        credit_reg = _ar_joint_additional_credit(
            tax_unit, period, parameters, reg_income
        )
        credit_low = _ar_joint_additional_credit(
            tax_unit, period, parameters, low_income
        )
        reg_after_credit = max_(total_main_rate - credit_reg, 0)
        low_after_credit = where(
            np.isfinite(low_income_tax),
            max_(low_income_tax - credit_low, 0),
            np.inf,
        )
        return np.isfinite(low_income_tax) & (reg_after_credit > low_after_credit)
