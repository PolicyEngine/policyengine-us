from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_monthly_joint_claim,
    _ssi_spouse_index,
)


class ssi_couple_computation_applies(Variable):
    value_type = bool
    entity = Person
    label = "SSI couple computation applies"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.414",
        "https://www.ecfr.gov/current/title-20/section-416.1801",
        "https://secure.ssa.gov/poms.nsf/lnx/0500501154",
    )

    def formula(person, period, parameters):
        joint_claim = _ssi_monthly_joint_claim(person, period)

        # 20 CFR 416.414(b)(2): Both in facility → couple computation
        # still applies ($60/month = $30 each).
        # 20 CFR 416.414(b)(3): One in facility → benefits computed
        # separately, each using their own countable income.
        # This variable intentionally does not change joint-claim status
        # or SSI spouse/individual classification. POMS SI 02005.050
        # turns on whether the facility separation is temporary or
        # permanent, and PolicyEngine does not currently model intent to
        # return. We therefore scope this variable to the benefit-
        # computation rule that 416.414(b) applies in either case.
        # NOTE: Without intent to return, the model also omits SSI's couple
        # eligibility test during a temporary absence: eligibility subtracts
        # the couple's combined countable income from the couple rate, and
        # only then is each spouse paid on their own income
        # (POMS SI 02005.050 B.3; PolicyEngine/policyengine-us#10851).
        return joint_claim & ~ssi_facility_separates_spouses(person, period)


def ssi_facility_separates_spouses(person, period):
    """Whether one of the co-resident spouses has a facility budget this month."""
    arrangement = person("ssi_federal_living_arrangement", period)
    in_facility = arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
    spouse = _ssi_spouse_index(person, period.this_year)
    return (spouse >= 0) & (in_facility != in_facility[np.maximum(spouse, 0)])
