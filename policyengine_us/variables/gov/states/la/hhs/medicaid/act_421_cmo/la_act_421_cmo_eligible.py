from policyengine_us.model_api import *


class la_act_421_cmo_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.LA
    label = "Eligible for Louisiana's Act 421 Children's Medicaid Option"
    documentation = (
        "Annual determination under LAC 50:III.2331(C)-(E). Report the "
        "child's own monthly countable income and countable resources at "
        "assessment. The child's disability finding alone cannot establish "
        "institutional level of care, home safety or cost effectiveness."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_3",
        "https://www.law.cornell.edu/cfr/text/42/435.225",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331",
        "https://www.medicaid.gov/medicaid/spa/downloads/LA-23-0002.pdf#page=34",
        "https://www.law.cornell.edu/cfr/text/20/416.1205",
        "https://www.law.cornell.edu/uscode/text/8/1641",
    )

    def formula_2026(person, period, parameters):
        assessed = person("la_act_421_cmo_level_of_care_met", period)
        if not assessed.any():
            return False
        gov = parameters(period).gov
        p = gov.states.la.hhs.medicaid.act_421_cmo
        # Section III-2331(C)(2) requires citizenship or qualified status,
        # even when other Medicaid groups cover lawfully present children.
        status = person("immigration_status", period).decode_to_str()
        qualified = np.isin(
            status, gov.hhs.medicaid.eligibility.eligible_immigration_statuses
        )
        ssi = gov.ssa.ssi
        income = person("la_act_421_cmo_monthly_income", period)
        resources = person("la_act_421_cmo_resources", period)
        return (
            assessed
            & (person("age", period) < p.age_limit)
            & qualified
            & person("is_federal_medicaid_immigration_status_eligible", period)
            & person("is_ssi_disabled", period)
            & person("la_act_421_cmo_safe_at_home", period)
            & person("la_act_421_cmo_cost_effective", period)
            & (income >= 0)
            & (income <= p.income_limit_rate * ssi.amount.individual)
            & (resources >= 0)
            & (resources <= ssi.eligibility.resources.limit.individual)
        )
