from policyengine_us.model_api import *


class pell_grant(Variable):
    value_type = float
    entity = Person
    label = "Pell Grant"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partA-subpart1-sec1070a.htm",
        "https://www.govinfo.gov/content/pkg/CFR-2022-title34-vol4/pdf/CFR-2022-title34-vol4-sec690-62.pdf#page=1",
    )

    def formula(person, period, parameters):
        coa = person("cost_of_attending_college", period)
        p = parameters(period).gov.ed.pell_grant

        if p.uses_sai:
            sai = person("pell_grant_sai", period)
            eligibility = person("pell_grant_eligibility_type", period)
            max_pell = p.amount.max
            # 20 U.S.C. 1070a(b)(1)(B): the total maximum Pell Grant less the
            # SAI (a negative SAI counts as zero), rounded to the nearest $5,
            # if the SAI is below the maximum and the result reaches the
            # minimum award.
            increment = p.amount.rounding_increment
            calculated = np.round((max_pell - max_(sai, 0)) / increment) * increment
            calculated_eligible = (sai < max_pell) & (calculated >= p.amount.min)
            uncapped = select(
                [
                    # (A) maximum award.
                    eligibility == eligibility.possible_values.MAXIMUM,
                    calculated_eligible,
                    # (C) minimum award for the income groups it guarantees.
                    eligibility == eligibility.possible_values.MINIMUM,
                ],
                [max_pell, calculated, p.amount.min],
                default=0,
            )
            # (F), from 2026-27: no award when the SAI equals or exceeds a
            # multiple of the total maximum Pell Grant.
            high_sai = p.sai.high_sai_ineligibility
            if high_sai.in_effect:
                uncapped = where(
                    sai >= max_pell * high_sai.max_pell_multiple, 0, uncapped
                )
        else:
            months_in_school = person("pell_grant_months_in_school", period)
            # Direct inputs and reforms can supply a fractional EFC.
            efc = np.floor(person("pell_grant_efc", period) + 0.5)
            # 20 U.S.C. 1070a(b)(2)-(4) (2018). Approximate the payment
            # schedules using their minimum and EFC ceiling, without binning
            # costs and EFCs at the midpoints of the table rows and columns.
            remaining_cost = coa - efc
            eligible = (efc <= p.efc.max_eligible) & (remaining_cost >= p.amount.min)
            scheduled = max_(p.amount.max - efc, p.amount.min)
            amount = where(eligible, min_(scheduled, remaining_cost), 0)
            prorated = amount * (months_in_school / p.months_in_school_year)
            # Costs and EFC cover the full year, so the limit applies before
            # proration. It applies again after it because more than nine
            # months would otherwise exceed the remaining cost.
            uncapped = min_(prorated, remaining_cost)

        max_amount = min_(coa, p.amount.max)
        return max_(0, min_(max_amount, uncapped))
