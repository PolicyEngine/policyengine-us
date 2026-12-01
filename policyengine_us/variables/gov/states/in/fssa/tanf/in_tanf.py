from policyengine_us.model_api import *
from policyengine_us.tools.tanf import tanf_status_reports


class in_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-2-5",
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4-4",
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=42",
        "https://www.in.gov/fssa/dfr/files/TANF-State-Plan-Renewal-eff-Jan-1-2023.pdf#page=27",
    )
    defined_for = "in_tanf_eligible"

    def formula(spm_unit, period, parameters):
        maximum_benefit = spm_unit("in_tanf_maximum_benefit", period)
        countable_income = spm_unit("in_tanf_countable_income_for_payment", period)
        benefit = max_(maximum_benefit - countable_income, 0)
        # Cap at the maximum benefit so negative countable income cannot
        # inflate the grant above the maximum.
        return min_(benefit, maximum_benefit)

    def formula_2011_10_01(spm_unit, period, parameters):
        regular_grant = in_tanf.formula(spm_unit, period, parameters)
        eligible = spm_unit("in_tanf_minimum_grant_eligible", period)
        paid = spm_unit.filled_array(False)

        # Work back through uninterrupted minimum-grant months until a
        # reported payment or a modeled regular grant starts the sequence.
        previous = period
        while np.any(eligible):
            previous = previous.last_month
            eligible = eligible & spm_unit("in_tanf_enrolled", previous)
            if not np.any(eligible):
                break
            # A cash report must cover the payment month.
            current_receipt = spm_unit("receives_tanf", previous)
            receipt = next(
                (
                    current_receipt if known == previous else reported
                    for known, reported in tanf_status_reports(
                        spm_unit, "receives_tanf", previous
                    )
                    if known.stop >= previous.stop
                ),
                False,
            )
            paid |= eligible & receipt
            eligible &= ~np.asarray(receipt)
            if not np.any(eligible):
                break

            prior_regular = in_tanf.formula(spm_unit, previous, parameters)
            prior_eligible = spm_unit("in_tanf_eligible", previous)
            regular_paid = prior_eligible & (prior_regular > 0)
            paid |= eligible & regular_paid
            eligible &= ~regular_paid & spm_unit(
                "in_tanf_minimum_grant_eligible", previous
            )

        p = parameters(period).gov.states["in"].fssa.tanf
        return where(paid, p.amount_of_assistance.minimum_grant, regular_grant)
