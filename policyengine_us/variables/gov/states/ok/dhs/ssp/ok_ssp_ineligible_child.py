from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


def ok_ssp_receives_public_assistance(person, period):
    """Check reported receipt without calculating TANF, which depends on SSP."""
    # OAC 340:15-1-5(c)(5)(B)(iii) excludes children receiving TANF.
    receipt = person(
        "ssi_receives_public_income_maintenance", period.this_year
    ) | person("ok_ssp_included_in_tanf_benefit", period.this_year)
    unit = person.spm_unit.reference_entity
    payment = monthly_input(unit, period, "ok_tanf")
    if payment is None:
        payment = annual_input(unit, period, "ok_tanf")
    if payment is None:
        return receipt
    # A grant for a multi-person unit cannot identify which children
    # receive TANF. Rely on the individual flag for those children.
    return receipt | unit.project((unit.nb_persons() == 1) & (payment > 0))


class ok_ssp_ineligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma SSP ineligible child"
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        # OAC 340:15-1-2, as proposed in OKDHS circulation WF 22-15.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-15%20Circulation.pdf#page=7",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-6",
    )
    documentation = (
        "An SSI-ineligible child whom Oklahoma also counts: younger than 18 "
        "and not blind or disabled. Oklahoma gives no allocation for an "
        "older student."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.dhs.ssp
        # OAC 340:15-1-2 excludes blind and disabled children regardless
        # of whether their immigration status permits SSI eligibility.
        younger = person("age", period.this_year) < p.ineligible_child_age_limit
        return (
            person("is_ssi_ineligible_child", period)
            & younger
            & ~person("is_ssi_aged_blind_disabled", period.this_year)
        )
