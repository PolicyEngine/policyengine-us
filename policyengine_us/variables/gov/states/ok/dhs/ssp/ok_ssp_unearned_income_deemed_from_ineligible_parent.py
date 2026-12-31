from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_child_allocation_monthly import (
    ssi_child_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed._need_based_aid import (
    receives_need_based_aid,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent.ssi_unearned_income_deemed_from_ineligible_parent_monthly import (
    all_parents_receive_need_based_aid,
)


class ok_ssp_unearned_income_deemed_from_ineligible_parent(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma SSP income deemed from ineligible parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        # OAC 317:35-5-42(b)(9)(A), (i), (l)(2), (l)(4), (n)(1) and (n)(2).
        "https://www.oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/eligibility-and-countable-income/countable-income-and-resources/determination-of-countable-income-for-individuals-categorically-.html",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-6",
        # OKDHS Appendix C-1, Schedule VIII.C.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-1.pdf#page=4",
        # OKDHS circulation WF 22-15, PDF pages 7-8.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-15%20Circulation.pdf#page=7",
    )
    documentation = (
        "Monthly SSP parental deeming for applicants younger than 18, with "
        "allocations limited to children younger than 18 (OAC 340:15-1-2) "
        "and no allocation for a child receiving public income maintenance. "
        "A positive Oklahoma TANF amount entered for a one-person SPM unit "
        "counts as receipt. In larger units, set "
        "ssi_receives_public_income_maintenance for each recipient child. "
        "Oklahoma rounds each monthly earned and unearned income source "
        "before combining parents' income and applying exclusions."
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        # OAC 340:15-1-6(b)(1) imports the state parental-deeming procedure.
        # The state procedure deems to blind or disabled children under 18.
        siblings = person("ok_ssp_ineligible_child", period)
        allocations = siblings * ssi_child_allocation(
            person,
            period,
            parameters,
            ineligible_child=siblings,
            base_amount=parameters(period).gov.states.ok.dhs.ssp.child_allocation,
        )

        def rounded_income(month, name, sources, excluded=()):
            supplied = monthly_input(person, month, name)
            if supplied is not None:
                return supplied
            annual = annual_input(person, month, name)
            if annual is not None:
                return annual / MONTHS_IN_YEAR
            # OAC 317:35-5-42(i): round monthly sources before pooling
            # parents' income. Preserve losses when netting earnings.
            total = 0
            for source in sources:
                if source not in excluded:
                    amount = person(source, month)
                    total = total + where(amount >= 0, np.floor(amount + 0.5), amount)
            return total

        def earned_for_month(month):
            return rounded_income(
                month,
                "ssi_earned_income",
                parameters(month).gov.ssa.ssi.income.sources.earned,
            )

        gov = parameters(period).gov
        unearned = rounded_income(
            period,
            "ssi_unearned_income",
            gov.ssa.ssi.income.sources.unearned,
            gov.states.ok.dhs.ssp.excluded_unearned_sources,
        )

        deemed = ssi_parental_deemed_income(
            person,
            period,
            parameters,
            allocations,
            # OAC 317:35-5-42(b)(9) deems parental income to blind/disabled applicants under 18.
            deeming_children=person("is_child", period.this_year),
            unearned=unearned,
            earned_income=earned_for_month,
        )
        # OAC 317:35-5-42(l)(2) leaves out the income behind need-based aid.
        if not np.any(receives_need_based_aid(person, period)):
            return deemed
        return where(all_parents_receive_need_based_aid(person, period), 0, deemed)
