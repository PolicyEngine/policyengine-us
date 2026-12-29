from policyengine_us.model_api import *


class tn_ecf_choices_worker_ssi_income(Variable):
    value_type = float
    entity = Person
    label = "Tennessee ECF CHOICES worker SSI budget without the worker's earnings"
    definition_period = MONTH
    defined_for = StateCode.TN
    default_value = -1
    unit = USD
    documentation = (
        "Monthly countable income excluding the worker's earnings under "
        "1200-13-20-.08(6)(d)5(ii). Provide the agency amount for a child or "
        "co-resident spouse, including applicable deeming, or for a qualified "
        "income trust. Report spousal deeming separately. A negative amount "
        "indicates a missing assessment."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tn.tenncare.medicaid.ecf_choices.worker
        minor = person("monthly_age", period) < p.parent_deeming_age_limit
        married = person("is_ssi_married_and_co_resident", period.this_year)
        unearned = add(
            person,
            period,
            ["ssi_unearned_income", "ssi_in_kind_support_and_maintenance_monthly"],
        )
        # Rule .06(3)(e)1 also excludes a share of absent-parent support.
        unearned = unearned - person("ssi_child_support_exclusion", period)
        disregard = parameters(period).gov.ssa.ssi.income.exclusions.general
        return where(minor | married, -1, max_(unearned - disregard, 0))
