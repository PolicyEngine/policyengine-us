from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
        # PM 09-02-04-b: a relative doesn't live with somebody in a hospital
        # or medical facility. County sheltered care follows its general rule.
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
        # A child's full month in hospital and county sheltered care also
        # separate budgets without changing the long-term care standard.
        arrangement = person("ssi_federal_living_arrangement", period)
        apart = (
            custody
            | person("il_aabd_long_term_care_resident", period)
            | person("il_aabd_county_sheltered_care", period)
            | person("ssi_lives_in_medical_treatment_facility", period)
            | (arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY)
        )
        separate_budgets = apart | apart[spouse]
        spouse_has_more_income = countable_income[spouse] > countable_income
        budget = countable_income + where(
            both_applying & spouse_has_more_income & ~separate_budgets,
            excess[spouse],
            0,
        )
        # WAG 09-02-03-b: a spouse at home who isn't applying gives the net
        # income above their own needs, but no SSI. So do the parents of a child
        # under 18. A facility stay or custody separates the parent and child
        # whether it is the parent or the child who is away.
        supported = (spouse_index >= 0) & applicant & ~applicant[spouse]
        supported = supported & ~separate_budgets
        year = period.this_year
        child = applicant & person("is_child", year) & ~apart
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
        parents = person("is_ssi_ineligible_parent", year) & ~apart
        parental_support = where(parents, support, 0)
        from_parents = person.spm_unit.sum(parental_support)
        # An ID naming an absent parent still rules out the unit-wide proxy.
        linked = child & has_parent_ids(person, year)
        if np.any(linked):
            first, second = co_resident_parent_indices(person, year)
            named = np.column_stack((first[linked], second[linked]))
            partners = np.where(named >= 0, spouse_index[np.maximum(named, 0)], -1)
            relatives = np.sort(np.column_stack((named, partners)), axis=1)
            # Married parents may each appear twice. Skip duplicates and -1.
            distinct = np.diff(relatives, axis=1, prepend=-1) > 0
            amounts = parental_support[np.maximum(relatives, 0)]
            from_parents[linked] = np.where(distinct, amounts, 0).sum(axis=1)
        return (
            budget
            + where(supported, support[spouse], 0)
            + where(child, from_parents, 0)
        )
