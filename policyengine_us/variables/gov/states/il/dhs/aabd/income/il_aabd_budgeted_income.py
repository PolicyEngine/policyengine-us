from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class il_aabd_budgeted_income(Variable):
    value_type = float
    entity = Person
    label = "Illinois AABD countable income including support from a spouse or parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=56693",
        "https://www.dhs.state.il.us/page.aspx?item=56700",
        # PM and WAG 09-02-03-b: support from a relative at home.
        "https://www.dhs.state.il.us/page.aspx?item=15767",
        "https://www.dhs.state.il.us/page.aspx?item=15768",
        # PM 09-02-04-b: a relative doesn't live with a facility resident.
        "https://www.dhs.state.il.us/page.aspx?item=15775",
        # 89 Ill. Adm. Code 113.111 protects SSI from diversion.
        "https://www.ilga.gov/commission/jcar/admincode/089/089001130C01110R.html",
    )

    def formula(person, period, parameters):
        return person("il_aabd_countable_income", period)

    def formula_2012_05_09(person, period, parameters):
        countable_income = person("il_aabd_countable_income", period)
        needs = person("il_aabd_need_standard_person", period)
        applicant = person("il_aabd_non_financial_eligible_person", period)
        ssi = person("ssi", period)
        exemption = parameters(period).gov.states.il.dhs.aabd.income.exemption.flat
        # Allocate the flat exemption to SSI first when computing the non-SSI cap.
        countable_ssi = max_(ssi - exemption, 0)
        non_ssi_income = max_(countable_income - countable_ssi, 0)
        excess = min_(max_(countable_income - needs, 0), non_ssi_income)

        spouse_index = _ssi_spouse_index(person, period.this_year)
        spouse = max_(spouse_index, 0)
        both_applying = (spouse_index >= 0) & applicant & applicant[spouse]
        # Keep separate budgets even when the report does not establish duration.
        status = person.spm_unit("il_aabd_institutional_status", period)
        custody = (
            person("is_incarcerated", period)
            | person("il_aabd_incarcerated_full_month", period)
            | (status == status.possible_values.D)
        )
        # A relative doesn't live with a facility resident, not even one who
        # shares the room there, so no excess reaches the other spouse.
        apart = custody | person("il_aabd_long_term_care_resident", period)
        separate_budgets = apart | apart[spouse]
        spouse_has_more_income = countable_income[spouse] > countable_income
        budget = countable_income + where(
            both_applying & spouse_has_more_income & ~separate_budgets,
            excess[spouse],
            0,
        )
        # WAG 09-02-03-b: a spouse at home who isn't applying gives the net
        # income above their own needs, but no SSI. So do the parents of a child
        # under 18. SSI covers the allowance of a resident child, so the child's
        # part needs no test of where each of them lives.
        supported = (spouse_index >= 0) & applicant & ~applicant[spouse]
        supported = supported & ~separate_budgets
        year = period.this_year
        child = applicant & person("is_child", year)
        if not np.any(supported | child):
            return budget
        own_needs = add(
            person,
            period,
            [
                "il_aabd_grant_amount",
                "il_aabd_utility_allowance_person",
                "il_aabd_personal_allowance",
                "il_aabd_shelter_allowance",
            ],
        )
        earnings = person("il_aabd_gross_earned_income", period)
        expenses = person("il_aabd_expense_exemption_person", period)
        net_income = max_(earnings - expenses, 0) + person(
            "il_aabd_gross_unearned_income", period
        )
        support = max_(min_(net_income - own_needs, net_income - ssi), 0)
        parents = person("is_ssi_ineligible_parent", year)
        from_parents = person.spm_unit.sum(where(parents, support, 0))
        return (
            budget
            + where(supported, support[spouse], 0)
            + where(child, from_parents, 0)
        )
