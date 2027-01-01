from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_tanf_pregnancy_special_need import (
    pregnancy_payment,
)


class ca_tanf_recipient_financial_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "California CalWORKs Recipient Financial Test"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/earned-income-disregards.html",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/11EAS.docx",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx",
    )

    def formula(spm_unit, period, parameters):
        maximum_payment = spm_unit("ca_tanf_maximum_payment", period)
        countable_income = spm_unit("ca_tanf_countable_income_recipient", period)
        # Per MPP 44-207.211, applicants are tested against the MAP for the AU.
        # Per MPP 44-207.212, an enrolled unit stays eligible up to its income
        # reporting threshold, and per MPP 44-315.46 income above the MAP is
        # applied to the pregnancy special need, so an enrolled unit is tested
        # against the MAP plus that payment.
        enrolled = spm_unit("is_tanf_enrolled", period.first_month)
        pregnancy_special_need = add(
            spm_unit, period, ["ca_tanf_pregnancy_special_need"]
        )
        # The grant goes by the month, and this test covers the year. Count a
        # payment for each month here, so that the end of a pregnancy doesn't
        # take away the grants of the months before it.
        every_month = sum(
            pregnancy_payment(spm_unit, month, parameters)
            for month in period.get_subperiods(MONTH)
        )
        pregnancy_special_need = max_(pregnancy_special_need, every_month)
        threshold = maximum_payment + where(enrolled, pregnancy_special_need, 0)
        return countable_income < threshold
