from policyengine_us.model_api import *


class pell_grant(Variable):
    value_type = float
    entity = Person
    label = "Pell Grant"
    definition_period = YEAR
    unit = USD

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
                # 20 USC 1070a(d)(6). Educational assistance is a proxy for
                # non-federal grants. It does not distinguish federal aid.
                grants = person("educational_assistance", period)
                uncapped = where(grants >= coa, 0, uncapped)
        else:
            months_in_school = person("pell_grant_months_in_school", period)
            efc = person("pell_grant_efc", period)
            unbounded = coa - efc
            amount = where(unbounded < p.amount.min, 0, unbounded)
            uncapped = amount * (months_in_school / p.months_in_school_year)

        max_amount = min_(coa, p.amount.max)
        return min_(max_amount, uncapped)
