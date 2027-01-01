from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_family_member import (
    family_size,
)


def _scheduled_biweekly_copay(spm_unit, period, parameters):
    p = parameters(period).gov.states.mn.dcyf.ccap.copay.biweekly
    annual_income = spm_unit("mn_ccap_countable_income", period.this_year)
    # Copayment schedules are published by household size from 2 through 13.
    # Households with 13 or more people use the 13-person column.
    size = family_size(spm_unit, period.this_year)
    return select(
        [
            size <= 2,
            size == 3,
            size == 4,
            size == 5,
            size == 6,
            size == 7,
            size == 8,
            size == 9,
            size == 10,
            size == 11,
            size == 12,
        ],
        [
            p.size_2.calc(annual_income),
            p.size_3.calc(annual_income),
            p.size_4.calc(annual_income),
            p.size_5.calc(annual_income),
            p.size_6.calc(annual_income),
            p.size_7.calc(annual_income),
            p.size_8.calc(annual_income),
            p.size_9.calc(annual_income),
            p.size_10.calc(annual_income),
            p.size_11.calc(annual_income),
            p.size_12.calc(annual_income),
        ],
        default=p.size_13.calc(annual_income),
    )


def _prior_months_in_eligibility_period(spm_unit, period):
    # Only consecutive months of reported enrollment establish a history.
    # Count back to each family's most recent reported renewal or enrollment
    # start. Without a more recent boundary, retain the annual fallback.
    enrolled = np.ones(spm_unit.count, dtype=bool)
    months = np.zeros(spm_unit.count, dtype=int)
    while period.start.year >= FIRST_MODELED_YEAR and has_input_for_period(
        spm_unit.simulation, "mn_ccap_enrolled", period
    ):
        enrolled &= spm_unit("mn_ccap_enrolled", period)
        if not enrolled.any():
            break
        months += enrolled
        if has_input_for_period(
            spm_unit.simulation, "mn_ccap_at_redetermination", period
        ):
            enrolled &= ~spm_unit("mn_ccap_at_redetermination", period)
        period = period.offset(-1)
    return max_(months - 1, 0) % MONTHS_IN_YEAR


class mn_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Minnesota CCAP family copayment"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413O-ENG#page=6",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413N-ENG#page=6",
        "https://www.revisor.mn.gov/statutes/2024/cite/142E.15#stat.142E.15.2",
        "https://www.dhs.state.mn.us/main/idcplg/?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=CCAP_0621",
    )

    def formula(spm_unit, period, parameters):
        biweekly_copay = _scheduled_biweekly_copay(spm_unit, period, parameters)
        # The fee may decrease but cannot rise again before redetermination.
        prior_months = _prior_months_in_eligibility_period(spm_unit, period)
        for offset in range(1, MONTHS_IN_YEAR):
            protected = prior_months >= offset
            if not protected.any():
                break
            prior_fee = _scheduled_biweekly_copay(
                spm_unit, period.offset(-offset), parameters
            )
            biweekly_copay = where(
                protected, min_(biweekly_copay, prior_fee), biweekly_copay
            )
        # Convert the biweekly copayment to a monthly amount (26 biweekly pay
        # periods per year over 12 months).
        return biweekly_copay * (WEEKS_IN_YEAR / 2) / MONTHS_IN_YEAR
