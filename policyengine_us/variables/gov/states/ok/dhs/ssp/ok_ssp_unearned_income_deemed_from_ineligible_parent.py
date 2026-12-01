from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.gov.states.ok.dhs.ssp._ok_ssp_income import (
    OHCA_INCOME_RULE_REVISION,
)


class _GrossEarningsPopulation:
    """Supply gross earnings to the shared Oklahoma parental budget."""

    def __init__(self, person, earned_income):
        self._person = person
        self._earned_income = earned_income

    def __getattr__(self, name):
        return getattr(self._person, name)

    def __call__(self, variable, period):
        if variable == "ssi_earned_income":
            return self._earned_income
        return self._person(variable, period)


class ok_ssp_unearned_income_deemed_from_ineligible_parent(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma SSP income deemed from ineligible parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        # OAC 317:35-5-42(b)(9)(A) and (n)(1).
        "https://www.oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/eligibility-and-countable-income/countable-income-and-resources/determination-of-countable-income-for-individuals-categorically-.html",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-6",
        # OAC 340:15-1-2, as proposed in OKDHS circulation WF 22-15.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-15%20Circulation.pdf#page=7",
    )
    documentation = (
        "SSI's monthly parental deeming, with the ineligible-child "
        "allocation limited to children younger than 18 (OAC 340:15-1-2) "
        "and wages counted before cafeteria-plan deductions."
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        # OAC 340:15-1-6(b)(1) imports the state parental-deeming procedure.
        # Keep SSI's allocation amount and its reduction by the child's
        # income; only the children who receive one follow Oklahoma.
        allocations = person(
            "ssi_ineligible_child_allocation_monthly", period
        ) * person("ok_ssp_ineligible_child", period)
        if (
            period.start >= OHCA_INCOME_RULE_REVISION
            and annual_input(person, period, "ssi_earned_income") is None
        ):
            # OAC 317:35-5-42(b)(9)(A) counts wages before payroll deductions.
            sources = parameters(period).gov.ssa.ssi.income.sources.earned
            earned_income = add(person, period, sources)
            person = _GrossEarningsPopulation(person, earned_income)
        return ssi_parental_deemed_income(person, period, parameters, allocations)
