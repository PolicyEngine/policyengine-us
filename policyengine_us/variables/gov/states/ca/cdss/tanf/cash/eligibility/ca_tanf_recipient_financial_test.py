from policyengine_us.model_api import *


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
        # against the MAP plus that payment. MPP 44-207.111 considers a
        # qualifying returner a current recipient, so it gets the same threshold.
        current_recipient = spm_unit("ca_tanf_considered_current_recipient", period)
        pregnancy_special_need = add(
            spm_unit, period, ["ca_tanf_pregnancy_special_need"]
        )
        threshold = maximum_payment + where(
            current_recipient, pregnancy_special_need, 0
        )
        # The 50% disregard can leave half a cent, so restore the stored income to
        # the half cent before comparing. The limits are whole dollars.
        half_cents = np.round(countable_income.astype(np.float64) * 200)
        return half_cents < np.round(threshold.astype(np.float64) * 200)
