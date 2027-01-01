from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility.nv_ccdp_protective_care_group import (
    child_of_foster_teen,
    foster_parent_is_minor,
    nv_ccdp_child_in_month,
)
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility._nv_ccdp_income import (
    nv_ccdp_income_limit,
    nv_ccdp_monthly_income,
    nv_ccdp_person_net_income,
)
from policyengine_us.variables.gov.states.nv.dwss.ccdp.nv_ccdp_smi import (
    nv_ccdp_monthly_smi,
)


class nv_ccdp_protective_care_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Nevada CCDP income eligibility for a child in protective care"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=43",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=70",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/CC_PT_06-25_ANNUAL_INCOME_CHANGES_10.02.2025.pdf#page=1",
    )

    def formula_2024_07_01(person, period, parameters):
        year = period.this_year
        group = person("nv_ccdp_protective_care_group", period)
        size = np.bincount(group)[group]
        annual_income = nv_ccdp_person_net_income(person, year, parameters)
        # MS 306.48 exempts the wages of a minor parent who attends school.
        served, teen = child_of_foster_teen(person, period, parameters)
        pupil = np.zeros(person.count, dtype=bool)
        pupil[teen[served]] = True
        school = person("is_in_k12_school", year) | ~reported(
            person, "is_in_k12_school", year
        )
        pupil &= school & foster_parent_is_minor(person, period, parameters)
        annual_income = annual_income - pupil * person("employment_income", year)
        group_income = np.bincount(group, weights=annual_income)[group]
        monthly_income = nv_ccdp_monthly_income(group_income)
        state = person.household("state_code_str", year)
        monthly_smi = nv_ccdp_monthly_smi(size, state, period, parameters)
        limit = nv_ccdp_income_limit(
            person.spm_unit.reference_entity,
            period,
            parameters,
            monthly_smi,
            project=True,
        )
        return (
            nv_ccdp_child_in_month(person, period, parameters)
            & (group > 0)
            & (monthly_income <= limit)
        )
