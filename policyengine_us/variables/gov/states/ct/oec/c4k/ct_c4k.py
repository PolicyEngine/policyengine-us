from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.ct_c4k_payment_rate import (
    payment_rate_factors,
)


class ct_c4k(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible"
    label = "Connecticut Care 4 Kids subsidy amount"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/care-4-kids-regulations/#rates",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k
        weeks_per_month = p.weeks_per_month
        # Remove accreditation from the uncapped weekly rate so that direct
        # inputs to the rate also work when calculating approved cost.
        _, approved_cost_bonus, rate_bonus = payment_rate_factors(
            spm_unit.members, period, p
        )
        weekly_rate = spm_unit.members("ct_c4k_payment_rate", period)
        ceiling = weekly_rate * weeks_per_month / (1 + approved_cost_bonus + rate_bonus)

        charge = spm_unit.members("ct_c4k_provider_charge", period)
        is_weekly = spm_unit.members("ct_c4k_provider_charge_is_weekly", period)
        reported = charge >= 0
        monthly_charge = where(is_weekly, charge * weeks_per_month, charge)

        # For unreported bills, allocate the remaining SPM-unit expenses in
        # proportion to the children's uncapped costs.
        unit_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        reported_expenses = spm_unit.sum(where(reported, monthly_charge, 0))
        unreported_ceiling = spm_unit.sum(where(reported, 0, ceiling))
        remaining_expenses = max_(unit_expenses - reported_expenses, 0)
        covered_share = np.divide(
            min_(remaining_expenses, unreported_ceiling),
            unreported_ceiling,
            out=np.zeros_like(unreported_ceiling),
            where=unreported_ceiling > 0,
        )
        approved_cost = where(
            reported,
            min_(ceiling, monthly_charge),
            ceiling * spm_unit.project(covered_share),
        )

        incentives = where(
            approved_cost > 0,
            approved_cost * approved_cost_bonus + ceiling * rate_bonus,
            0,
        )
        family_fee = spm_unit("ct_c4k_family_fee", period)
        approved_total = spm_unit.sum(approved_cost)
        return where(
            family_fee <= approved_total,
            approved_total + spm_unit.sum(incentives) - family_fee,
            0,
        )
