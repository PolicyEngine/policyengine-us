from policyengine_us.model_api import *
from policyengine_us.tools.general import earliest_input_year
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    dated_msp_participation,
    dated_ssi_receipt,
    full_benefit_medicaid_enrolled,
    lis_residence_eligible,
    msp_eligibility_proxy,
    reported_msp_participation,
)


class part_d_lis_deemed_in_second_half(Variable):
    value_type = bool
    entity = Person
    label = "Deemed eligible for Extra Help between July and December"
    documentation = (
        "Deeming in the second half of a year carries into the next year. "
        "Supply the determination if it is known. The default uses annual "
        "Medicare and full-benefit Medicaid enrollment and July through "
        "December SSI payments, reported SSI receipt or MSP payments. "
        "Annual SSI reports and MSP totals leave dates unknown. An msp entry "
        "for fewer than twelve months counts in each month it names. An annual "
        "msp total counts if the person is also eligible for the program in "
        "a month from July through December. For a person with no msp amount "
        "above zero in the year, that eligibility stands in for "
        "participation if their Extra Help take-up input is true that year. "
        "An msp of zero reads as not entered. Eligibility counts in these "
        "ways only from 2010, when the rule for July through December began."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=2",
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=2",
    )

    def formula_2006(person, period, parameters):
        first_input_year = earliest_input_year(person.simulation)
        if first_input_year is None or first_input_year > period.start.year:
            return person.filled_array(False)
        in_jurisdiction = lis_residence_eligible(person, period, parameters)
        medicare = person("medicare_enrolled", period) & in_jurisdiction
        if not medicare.any():
            return medicare
        second_half = period.start.offset(6, MONTH).period(MONTH, 6)
        medicaid = full_benefit_medicaid_enrolled(person, period)
        ssi = dated_ssi_receipt(person, second_half)
        # Before the June 2010 amendment, eligibility alone carries nothing over.
        p = parameters(second_half.start).gov.hhs.medicare.part_d.low_income_subsidy
        eligibility_carries = p.eligibility.msp_eligibility_carries_over
        msp = dated_msp_participation(
            person, second_half, use_eligibility=eligibility_carries
        )
        reported = person("part_d_lis_reported_first_deemed_month", period)
        second_half_report = (reported >= second_half.start.month) & (
            reported <= MONTHS_IN_YEAR
        )
        known = medicare & (medicaid | ssi | msp | second_half_report)
        # A person's own payments show whether they took part and when, so the
        # proxy is for people without any. A zero can't rule it out: once one
        # person has an msp input, Core stores a zero for everyone else.
        unreported = medicare & ~known & ~reported_msp_participation(person, period)
        if not eligibility_carries or not unreported.any():
            return known

        # As in part_d_lis_enrolled, the proxy deems only people who take up
        # the subsidy.
        takes_up = person("takes_up_part_d_lis_if_eligible", period)
        return known | (
            unreported & takes_up & msp_eligibility_proxy(person, second_half)
        )
