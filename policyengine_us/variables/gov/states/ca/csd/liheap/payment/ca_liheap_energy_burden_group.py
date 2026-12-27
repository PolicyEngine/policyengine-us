from policyengine_us.model_api import *


class ca_liheap_energy_burden_group(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    label = "California LIHEAP local energy burden group (zero is unsupported)"
    defined_for = StateCode.CA
    reference = (
        # PDF pages 200-201,295-296
        "https://www.csd.ca.gov/Shared%20Documents/2027-Final-LIHEAP-State-Plan.pdf#page=200",
        # PDF pages 257,282-283
        "https://www.csd.ca.gov/Shared%20Documents/2026-Final-LIHEAP-State-Plan.pdf#page=257",
        "https://maderacap.org/wp-content/uploads/2025/10/Agenda-and-Packet-for-October-9-2025-Updated.pdf#page=191",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.csd.liheap
        local = p.local.madera
        cent = p.income.monthly_rounding_increment
        # Annual flows approximate a representative month. Restore each
        # monetary input's cents before truncating the percentage to basis points.
        cost_cents = 0
        for source in p.energy_burden.expense_sources:
            amount = spm_unit(source, period).astype(float)
            cost_cents = cost_cents + np.rint(amount / cent).astype(np.int64)
        income = spm_unit("ca_liheap_countable_income", period)
        income_cents = np.rint(income.astype(float) / cent).astype(np.int64)
        scale = int(np.rint(1 / p.energy_burden.rounding_increment))
        burden = np.floor_divide(cost_cents * scale, max_(income_cents, 1))
        supported = (
            (income_cents > 0)
            & (cost_cents >= 0)
            & (cost_cents <= income_cents * local.maximum_energy_burden)
        )
        # Zero denotes missing policy coverage, not a first group or denial.
        madera_group = where(supported, local.energy_burden_group.calc(burden), 0)
        # Each local service provider sets its own burden ranges; only the
        # Madera plan was recovered, so other counties take the reported group.
        # The state payment table publishes groups 1-4, so a reported group
        # outside that range is clipped to the nearest published group.
        groups = [int(group) for group in p.payment.liquid_burden_addition]
        reported_group = clip(
            spm_unit("ca_liheap_local_energy_burden_group", period),
            min(groups),
            max(groups),
        )
        return where(
            spm_unit("ca_liheap_madera_plan_applies", period),
            madera_group,
            reported_group,
        )
