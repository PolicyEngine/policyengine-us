from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    ssi_abd_couple,
)
from policyengine_us.variables.gov.states.ca.cdss.capi._ca_capi_ssi_ssp_standard import (
    ca_spouse_receives_capi,
)


class is_ssi_spousal_deeming_applies_monthly(Variable):
    value_type = bool
    entity = Person
    label = "SSI spousal deeming applies"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1160#a_1",
        "https://www.law.cornell.edu/cfr/text/20/416.414#b_3",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://www.law.cornell.edu/cfr/text/20/416.1161#a_3",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501320141",
    )
    documentation = """
    Returns True when spousal deeming applies according to 20 CFR §416.1163.

    Spousal deeming applies when:
    1. Person is aged, blind, or disabled (not part of an eligible couple).
       SSI's noncitizen test is applied in is_ssi_eligible, so programs that
       use SSI methodology also deem spouse income to noncitizens.
    2. Spouse is ineligible and their income is not excluded for CAPI
    3. Spouse's leftover income (after child allocations) exceeds the difference
       between couple FBR and individual FBR

    When deeming applies, the benefit calculation uses the couple FBR instead
    of the individual FBR, recognizing that two people have higher expenses.
    """

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "is_ssi_spousal_deeming_applies")
        if supplied is not None:
            return supplied

        # NOTE: We do not model 416.1163(f)(5) (issue 10455).
        # Get spouse's deemed income (after child allocations)
        spouse_deemed_income = add(
            person,
            period,
            [
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
            ],
        )

        # Compare to FBR differential (couple rate - individual rate)
        p = parameters(period).gov.ssa.ssi.amount
        diff = p.couple - p.individual

        # Deeming applies when spouse's deemed income exceeds the differential
        # Note: regulation says "not more than" means ≤, so we use > for deeming
        applies = person("is_ssi_aged_blind_disabled", period) & (
            spouse_deemed_income > diff
        )
        # 416.1160(a)(1), 416.414(b)(3): use separate incomes when only
        # one of two aged, blind or disabled spouses is in covered care.
        if np.any(applies):
            applies = applies & ~ssi_abd_couple(person, period, separated=True)
        # 416.1161(a)(2)-(3): exclude income used to compute public
        # income-maintenance payments, including California CAPI.
        if np.any(
            applies & (person.household("state_code", period.this_year) == StateCode.CA)
        ):
            applies = applies & ~ca_spouse_receives_capi(person, period, parameters)
        return applies
