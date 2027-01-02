from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    ssi_spouse_deeming_applies,
)


class is_ssi_spousal_deeming_applies_monthly(Variable):
    value_type = bool
    entity = Person
    label = "SSI spousal deeming applies"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://www.ecfr.gov/current/title-20/section-416.1163#p-416.1163(f)(5)",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320400",
    )
    documentation = """
    Returns True when spousal deeming applies according to 20 CFR §416.1163.

    Spousal deeming applies when:
    1. Person is aged, blind, or disabled (not part of an eligible couple).
       SSI's noncitizen test is applied in is_ssi_eligible, so programs that
       use SSI methodology also deem spouse income to noncitizens.
    2. Spouse is ineligible (not aged/blind/disabled)
    3. Spouse's leftover income (after child allocations) exceeds the difference
       between couple FBR and individual FBR
    4. The $30 medical treatment facility rate does not apply to the person
       in the month

    When deeming applies, the benefit calculation uses the couple FBR instead
    of the individual FBR, recognizing that two people have higher expenses.
    """

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "is_ssi_spousal_deeming_applies")
        if supplied is not None:
            return supplied

        # Deeming applies when the spouse has more left after the allocations
        # than the difference between the couple and individual rates.
        exceeds_differential = ssi_spouse_deeming_applies(person, period, parameters)

        # 20 CFR 416.1163(f)(5): "If you become a resident of a medical care
        # facility and the $30 Federal benefit rate applies, we do not deem
        # your ineligible spouse's income to you to determine your eligibility
        # for SSI benefits beginning with the first month for which the $30
        # Federal benefit rate applies." The payment uses only the person's
        # own countable income, "excluding any income deemed to you" (416.414).
        # The model uses the $30 rate in every month with this arrangement, also
        # during a short stay in which SSA goes on paying the full rate.
        # NOTE: A spouse in a facility is still deemed (issue 10455, item 2).
        facility_rate_applies = (
            person("ssi_federal_living_arrangement", period)
            == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        )
        return exceeds_differential & ~facility_rate_applies
