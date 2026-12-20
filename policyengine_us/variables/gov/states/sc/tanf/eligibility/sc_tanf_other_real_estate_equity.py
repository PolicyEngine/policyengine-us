from policyengine_us.model_api import *


class sc_tanf_other_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina TANF countable non-homestead real estate equity"
    documentation = (
        "Countable equity in non-homestead real estate allocated to the "
        "South Carolina TANF assistance unit. Uses "
        "sc_tanf_other_real_estate_equity_override when provided (>= 0); "
        "otherwise defaults to an equal share of positive "
        "household_other_real_estate_equity across SPM units sharing the "
        "household."
    )
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20114.pdf#page=211",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=91",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=100",
    )

    def formula(spm_unit, period, parameters):
        # Prorate household-level non-homestead real estate equity across the
        # SPM units sharing the household so shared households do not double-
        # count the full household balance against every benefit group
        # (SC DSS TANF Manual §§6.4-6.5, §6.10(H)). Single-unit households
        # receive 100% of household_other_real_estate_equity.
        year = period.this_year
        equity = max_(
            spm_unit.household("household_other_real_estate_equity", year),
            0,
        )
        nb_persons = spm_unit.nb_persons()
        person_unit_weight = spm_unit.project(
            where(nb_persons > 0, 1.0 / max_(nb_persons, 1), 0.0)
        )
        units_per_household = np.round(
            spm_unit.members.household.sum(person_unit_weight)
        )
        units_for_spm_unit = max_(spm_unit.max(units_per_household), 1.0)
        prorated_equity = equity / units_for_spm_unit
        override = spm_unit("sc_tanf_other_real_estate_equity_override", year)
        return where(override >= 0, override, prorated_equity)
