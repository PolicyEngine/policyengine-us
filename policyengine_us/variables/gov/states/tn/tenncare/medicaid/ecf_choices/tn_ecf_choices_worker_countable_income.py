from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class tn_ecf_choices_worker_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Tennessee ECF CHOICES worker income for the individual poverty test"
    definition_period = MONTH
    defined_for = StateCode.TN
    default_value = -1
    unit = USD
    documentation = (
        "TennCare uses the worker's own income after SSI exclusions. Supply "
        "the assessed budget for minors, including any parental deeming or "
        "exception under 1200-13-20-.08(6)(d)5(i), and for qualified income "
        "trusts or special exclusions. A negative amount means unavailable."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tn.tenncare.medicaid.ecf_choices.worker
        minor = person("monthly_age", period) < p.parent_deeming_age_limit
        earned = person("tn_ecf_choices_worker_earnings", period)
        student = person(
            "ssi_blind_or_disabled_working_student_exclusion_monthly", period
        )
        unearned = add(
            person,
            period,
            ["ssi_unearned_income", "ssi_in_kind_support_and_maintenance_monthly"],
        )
        # Rule .06(3)(e)1 also excludes a share of absent-parent support.
        unearned = unearned - person("ssi_child_support_exclusion", period)
        # Rule .06(3)(e) deducts impairment expenses before halving earnings
        # and blind work expenses afterwards. Enter only allowable expenses.
        blind = person("is_blind", period.this_year)
        irwe = person("medicaid_ltss_impairment_related_work_expenses", period)
        bwe = person("medicaid_ltss_blind_work_expenses", period)
        net = _apply_ssi_exclusions_monthly(
            max_(earned - student, 0),
            max_(unearned, 0),
            parameters,
            period,
            impairment_work_expense=where(blind, 0, max_(irwe, 0)),
            blind_work_expense=where(blind, max_(bwe, 0), 0),
        )
        return where(minor, -1, net)
