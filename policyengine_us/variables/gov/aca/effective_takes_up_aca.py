from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    benchmark_plan_credit,
    uses_coverage_month_credit,
)

# Unitless threshold for treating net Silver premium share as strictly positive,
# preventing float32 rounding noise near $0 from triggering the zero-price jump
# while guaranteeing exact identity whenever s == s_ref.
POSITIVE_NET_PREMIUM_SHARE_THRESHOLD = 1e-6


class effective_takes_up_aca(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Effective ACA Marketplace subsidized take-up"
    documentation = (
        "Subsidized ACA Marketplace take-up after applying the constant "
        "semi-elasticity price response (gov.simulation."
        "aca_take_up_price_response) when enabled and aca_take_up_draw >= 0. "
        "Evaluates changes in the acyclic statutory benchmark net Silver "
        "premium share of MAGI, benchmark co-share, and zero-dollar premium "
        "status relative to stored reference-year anchors. Falls back "
        "identically to static takes_up_aca_if_eligible whenever the price "
        "response is disabled, aca_take_up_draw < 0 (default single-household "
        "and legacy dataset mode), or aca_ptc_before_filing_gate <= 0."
    )
    definition_period = YEAR
    reference = (
        "https://doi.org/10.1257/aer.20171455",
        "https://doi.org/10.1377/hlthaff.2019.00345",
        "https://doi.org/10.1093/restud/rdae020",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("takes_up_aca_if_eligible", period)

    def formula_2014(tax_unit, period, parameters):
        static_flag = tax_unit("takes_up_aca_if_eligible", period)
        p_gov = parameters(period).gov
        p = p_gov.simulation.aca_take_up_price_response
        if not p.enabled:
            return static_flag
        ab = getattr(p_gov, "abolitions", None)
        if ab is not None and (
            ("aca_ptc" in ab and bool(ab["aca_ptc"]))
            or ("assigned_aca_ptc" in ab and bool(ab["assigned_aca_ptc"]))
        ):
            return static_flag

        draw = tax_unit("aca_take_up_draw", period)
        active = draw >= 0
        if not active.any():
            return static_flag

        slcsp = max_(0.0, tax_unit("aca_ptc_slcsp", period))
        ptc = max_(0.0, tax_unit("aca_ptc_before_filing_gate", period))
        if period.start.year >= 2027:
            ptc = where(
                uses_coverage_month_credit(tax_unit, period),
                benchmark_plan_credit(tax_unit, period, parameters),
                ptc,
            )
        net_prem = max_(0.0, slcsp - ptc)

        magi = tax_unit("aca_magi", period)
        fpg = tax_unit("aca_fpg", period)
        magi_floor = max_(magi, max_(fpg, 1.0))
        s = np.clip(net_prem / magi_floor, 0.0, 1.0)
        raw_f = np.divide(
            net_prem,
            slcsp,
            out=np.where(ptc > 0, 0.0, 1.0),
            where=(slcsp > 0) & np.isfinite(slcsp),
        )
        raw_f = where(np.isposinf(slcsp) & np.isfinite(ptc), 1.0, raw_f)
        f = np.clip(raw_f, 0.0, 1.0)

        s_ref = np.clip(
            tax_unit("aca_take_up_reference_net_premium_share", period),
            0.0,
            1.0,
        )
        f_ref = np.clip(
            tax_unit("aca_take_up_reference_coshare", period),
            0.0,
            1.0,
        )
        p_ref = np.clip(
            tax_unit("aca_take_up_reference_probability", period),
            0.0,
            1.0,
        )

        pos_now = (s > POSITIVE_NET_PREMIUM_SHARE_THRESHOLD).astype(float)
        pos_ref = (s_ref > POSITIVE_NET_PREMIUM_SHARE_THRESHOLD).astype(float)
        dq = (
            p.net_premium_share_semi_elasticity * (s - s_ref)
            + p.coshare_semi_elasticity * (f - f_ref)
            + p.zero_premium_retention_bonus * (pos_now - pos_ref)
        )

        # Saturation-proof constant-semi-elasticity survival (exit, dq >= 0)
        # and complement-survival (entry, dq < 0), continuous at dq == 0.
        # Use expm1 for entry so tiny negative dq at p_ref == 0 avoids
        # catastrophic cancellation: 1 - (1 - p_ref) * exp(dq) == p_ref - (1 - p_ref) * expm1(dq).
        prob_exit = p_ref * np.exp(-max_(0.0, dq))
        prob_enter = p_ref - (1.0 - p_ref) * np.expm1(min_(0.0, dq))
        prob = where(dq >= 0, prob_exit, prob_enter)

        dynamic_flag = where(ptc > 0, draw < prob, static_flag)
        return where(active, dynamic_flag, static_flag)
