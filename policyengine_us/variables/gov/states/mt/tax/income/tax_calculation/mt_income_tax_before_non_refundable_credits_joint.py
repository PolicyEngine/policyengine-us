from policyengine_us.model_api import *


class mt_income_tax_before_non_refundable_credits_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Montana income tax before refundable credits when married couples file jointly"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        return add(
            tax_unit,
            period,
            ["mt_capital_gains_tax_joint", "mt_regular_income_tax_joint"],
        )

    def formula_2024(tax_unit, period, parameters):
        ordinary = tax_unit("mt_regular_income_tax_joint", period).astype(np.float64)
        gains = tax_unit("mt_capital_gains_tax_joint", period)
        entered = tax_unit("mt_schedule_ii_ordinary_income_ratio", period)
        person = tax_unit.members
        resident_pay = person("mt_military_retirement_pay_while_resident", period)
        resident_survivor = person(
            "mt_military_survivor_benefits_while_resident", period
        )
        filer = person("is_tax_unit_head_or_spouse", period)

        # Schedule II line 9 includes federally taxable pensions from every
        # service, even those that do not qualify for the WMRE exemption.
        pay = person("military_retirement_pay", period).astype(np.float64)
        survivor = person("military_retirement_pay_survivors", period).astype(
            np.float64
        )

        def before_move(annual, resident):
            return where(resident >= 0, max_(annual - resident, 0), 0)

        excluded = tax_unit.sum(
            filer
            * (
                before_move(pay + min_(survivor, 0), resident_pay)
                + before_move(survivor + min_(pay, 0), resident_survivor)
            )
        )

        # Assume all other ordinary income is from Montana. Remove the
        # same net long-term gain as mt_regular_income_tax_joint.
        gross = person("irs_gross_income", period).astype(np.float64)
        long_term = add(tax_unit, period, ["long_term_capital_gains"]).astype(
            np.float64
        )
        short_term = add(tax_unit, period, ["short_term_capital_gains"])
        net_gain = max_(0, min_(long_term, long_term + short_term))
        total = (
            tax_unit.sum(filer * gross)
            - tax_unit("loss_ald", period)
            - tax_unit("self_employment_tax_ald", period)
            - net_gain
        )
        inferred = where(
            total > 0, max_(0, total - excluded) / where(total > 0, total, 1), 1
        )
        ratio = where(entered >= 0, min_(entered, 1), inferred)
        return ordinary * ratio + gains
