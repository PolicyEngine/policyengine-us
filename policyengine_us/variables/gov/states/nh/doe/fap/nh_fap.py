from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class nh_fap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "New Hampshire Fuel Assistance Program benefit"
    documentation = (
        "Regular heating award from the season's schedule, using the larger of the "
        "actual heating cost and the heating-cost estimate, which uses the "
        "reported room count, or bedrooms (at least one room for a dwelling) "
        "when no room count is reported. "
        "Unsubsidized heat included in rent receives 0.625 of the scheduled "
        "whole-dollar amount. The PY25 matrix rounds each step to the nearest "
        "dollar with ties up. Later utility tables round up. The FY2026 and "
        "FY2027 state plans (item 2.3, page 8) say these "
        "renters' 'benefits are reduced', but no document for either year prints "
        "the rate. The PY25 matrix prints both heat-in-rent tables. The PY26 "
        "chart and PY2027 schedule (page 78) omit them. For those years the "
        "model infers the rate from the PY25 tables and each plan's "
        "estimated minimum benefit (item 2.6, page 9). This equals the schedule's "
        "lowest cell times 0.625, $100 for FY2026 (160 x 0.625) and $188 for "
        "FY2027 (300 x 0.625 = 187.5), and no plan names the minimum as a "
        "heat-in-rent award. Elsewhere on page 9, the FY2027 plan says "
        "these renters are 'eligible for a benefit' where the FY2026 plan said "
        "'eligible for a reduced benefit'. Periods 2025 and 2026 use the "
        "PY25 and PY26 benefit amounts and cost tiers, respectively. Both "
        "retain the PY2027 heating-cost estimate. "
        "Zero can mean an unsupported heating cost or fuel classification rather "
        "than legal ineligibility."
    )
    reference = (
        # PDF pages 10,17-21,57,74,76-78.
        "https://www.energy.nh.gov/sites/g/files/ehbemt551/files/inline-documents/sonh/fuel-assistance-program-procedures-manual.pdf#page=10",
        # FY2026 plan, PDF pages 8-9: items 2.3 and 2.6.
        "https://liheapch.acf.gov/docs/2026/state-plans/NH_Plan_2026.pdf#page=8",
        "https://liheapch.acf.gov/docs/2025/benefits-matricies/NH_BenefitMatrix_2025.pdf#page=1",
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/NH_BenefitMatrix_2026.pdf#page=1",
        # FY2027 plan, PDF pages 8-9: items 2.3 and 2.6.
        "https://liheapch.acf.gov/docs/2027/state-plans/NH_Plan_2027.pdf#page=8",
    )
    defined_for = "nh_fap_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.doe.fap
        size = spm_unit("nh_fap_household_size", period)
        state_group = spm_unit.household("state_group_str", period)
        # Use the guideline at the start of the modeled heating season.
        # Within-season February guideline changes are not separately modeled.
        poverty_guideline = fpg(
            size, state_group, period, parameters, year_lag=p.fpg_year_lag
        )
        income = spm_unit("nh_fap_countable_income", period)
        bounds = p.payment.income_band_upper_bound
        income_band = select(
            [
                income <= poverty_guideline * bounds.A,
                income <= poverty_guideline * bounds.B,
                income <= poverty_guideline * bounds.C,
                income <= poverty_guideline * bounds.D,
                income <= poverty_guideline * bounds.E,
            ],
            ["A", "B", "C", "D", "E"],
            default="F",
        )
        expense = spm_unit("nh_fap_heating_cost", period)
        thresholds = p.payment.heating_cost_threshold
        cost_band = select(
            [expense < thresholds.CC, expense < thresholds.BB, expense < thresholds.AA],
            ["DD", "CC", "BB"],
            default="AA",
        )
        delivered_benefit = p.payment.delivered_benefit[cost_band][income_band]
        heating_type = spm_unit("heating_type", period)
        multiplier = p.payment.benefit_multiplier[heating_type]

        # PY25 rounds each step half up. The PY26 and PY2027 utility tables
        # round up, and the model assumes the same rule for heat in rent.
        def round_award(amount):
            return where(p.payment.round_up, np.ceil(amount), np.floor(amount + 0.5))

        benefit = round_award(delivered_benefit * multiplier)
        # The PY25 rent tables apply the reduction to the rounded award.
        # Utility DD/F goes from $242 to $151, then to $94.
        heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
        heat_in_rent_benefit = round_award(benefit * p.payment.heat_in_rent_multiplier)
        benefit = where(heat_in_rent, heat_in_rent_benefit, benefit)
        # Unspecified and other fuels have no page 77 row; their zero
        # multiplier marks an unsupported amount.
        # The schedule is not capped at the household's actual heating cost.
        return where(expense > 0, benefit, 0)
