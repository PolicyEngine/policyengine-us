from policyengine_us.model_api import *


class il_tanf_initial_employment_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Illinois Temporary Assistance for Needy Families (TANF) initial employment deduction per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/08900112sections.html",  # 89 Ill. Adm. Code 112.141
        "https://www.dhs.state.il.us/page.aspx?item=15864",  # PM 10-02-02-c
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.il.dhs.tanf.income.initial_employment_deduction

        gross_earned_income = person("il_tanf_gross_earned_income", period)
        fpg = person.spm_unit("il_tanf_initial_employment_deduction_fpg", period)
        payment_level = person.spm_unit(
            "il_tanf_payment_level_for_initial_eligibility", period
        )
        initial_employment_deduction = max_(p.rate * fpg - payment_level, 0)
        is_employed = gross_earned_income > 0
        adult = person("il_tanf_adult_in_filing_unit", period)
        ied_eligible_person = is_employed & adult
        uncapped_ied = ied_eligible_person * initial_employment_deduction
        return max_(min_(gross_earned_income, uncapped_ied), 0)
