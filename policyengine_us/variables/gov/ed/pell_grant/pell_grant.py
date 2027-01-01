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
            if p.exclude_fully_funded_students:
                # 20 USC 1070a(d)(6) counts only non-federal grants. Total
                # educational assistance can include the Pell Grant itself.
                grants = person("non_federal_grant_aid", period)
                uncapped = where(grants >= coa, 0, uncapped)
        else:
            months_in_school = person("pell_grant_months_in_school", period)
            # Direct inputs and reforms can supply a fractional EFC.
            efc = max_(0, np.floor(person("pell_grant_efc", period) + 0.5))
            cost = np.floor(coa)
            width = p.amount.schedule_band_width
            # Full-time payment schedule (34 CFR 690.62). Cost rows start
            # at multiples of the width and stop before the maximum.
            row_start = np.floor(cost / width) * width
            row_end = min_(row_start + width, p.amount.max)
            row = where(
                cost >= p.amount.max, p.amount.max, np.floor((row_start + row_end) / 2)
            )
            # Zero has its own column. The last positive column includes
            # the EFC ceiling and can be narrower than the others.
            low = np.floor((efc - 1) / width) * width + 1
            high = min_(low + width - 1, p.efc.max_eligible)
            column = where(efc == 0, 0, np.floor((low + high) / 2))
            scheduled = where(efc <= p.efc.max_eligible, row - column, 0)
            # 20 U.S.C. 1070a(b)(3)-(4) limits the academic year's award
            # to remaining cost before testing the published minimum.
            remaining_cost = cost - efc
            annual = min_(scheduled, remaining_cost)
            amount = where(annual >= p.amount.min, annual, 0)
            prorated = amount * (months_in_school / p.months_in_school_year)
            # Costs and EFC cover the full year, so the limit applies before
            # proration. It applies again after it because more than nine
            # months would otherwise exceed the remaining cost.
            return max_(0, min_(min_(prorated, remaining_cost), p.amount.max))

        max_amount = min_(coa, p.amount.max)
        return min_(max_amount, uncapped)
